from datetime import date, datetime, timezone
from pathlib import Path
import base64, binascii, re
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, or_

from backend.app.dependencies import AdminUser, CurrentUser, Db
from backend.app.model import (Announcement, BadgeDefinition, Class, CurriculumDocument, DailyActivityReport, HomeMission,
    Meeting, Notification, Parent, Section, Student, StudentBadge, StudentEnrollment, Teacher, TeacherAssignment)

router = APIRouter(tags=["school features"])


def teacher_id(db, user):
    row = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
    if row is None: raise HTTPException(403, "Teacher profile not found")
    return row.id


def parent_id(db, user):
    row = db.scalar(select(Parent).where(Parent.user_id == user.id))
    if row is None: raise HTTPException(403, "Parent profile not found")
    return row.id


def require_section(db, user, section_id):
    if user.role == "admin": return
    if user.role != "teacher": raise HTTPException(403, "Only teachers and admins can manage this section")
    assigned = db.scalar(select(TeacherAssignment.id).where(TeacherAssignment.teacher_id == teacher_id(db, user),
        TeacherAssignment.section_id == section_id, TeacherAssignment.ended_at.is_(None)))
    if assigned is None: raise HTTPException(403, "You are not assigned to this section")


def notify_parents(db, kind, source_id, parent_ids, *, refresh=False):
    for pid in set(parent_ids):
        exists = db.scalar(select(Notification.id).where(Notification.parent_id == pid,
            Notification.source_type == kind, Notification.source_id == source_id))
        if exists is None: db.add(Notification(parent_id=pid, source_type=kind, source_id=source_id))
        elif refresh:
            row = db.get(Notification, exists)
            row.is_read = False
            row.created_at = datetime.now(timezone.utc)


def target_parents(db, kind, target_id):
    q = select(Student.parent_id).join(StudentEnrollment, StudentEnrollment.student_id == Student.id)
    if kind == "section": q = q.where(StudentEnrollment.section_id == target_id, StudentEnrollment.status == "active")
    elif kind == "class": q = q.join(Section, Section.id == StudentEnrollment.section_id).where(Section.class_id == target_id, StudentEnrollment.status == "active")
    else: return db.scalars(select(Parent.id)).all()
    return db.scalars(q.distinct()).all()


class ReportEntry(BaseModel):
    enrollment_id: int = Field(gt=0)
    homework_status: str
    focus_level: str
    participation: str
    remarks: str | None = None

class ReportSubmit(BaseModel):
    report_date: date
    records: list[ReportEntry] = Field(min_length=1)

class CurriculumInput(BaseModel):
    class_id: int = Field(gt=0)
    academic_year_id: int = Field(gt=0)
    file_name: str = Field(min_length=1, max_length=255)
    content_type: str = "application/octet-stream"
    file_data: str = Field(min_length=1)

class AnnouncementInput(BaseModel):
    target_type: str
    target_id: int | None = None
    title: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1)

class MeetingInput(BaseModel):
    target_type: str
    target_id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=180)
    details: str | None = None
    scheduled_at: datetime
    status: str = "scheduled"


@router.get("/activity-reports/sections/{section_id}/roster")
def report_roster(section_id: int, user: CurrentUser, db: Db, report_date: date):
    require_section(db, user, section_id)
    rows = db.execute(select(StudentEnrollment, Student, DailyActivityReport).join(Student, Student.id == StudentEnrollment.student_id)
        .outerjoin(DailyActivityReport, (DailyActivityReport.enrollment_id == StudentEnrollment.id) & (DailyActivityReport.report_date == report_date))
        .where(StudentEnrollment.section_id == section_id, StudentEnrollment.status == "active", Student.is_active.is_(True))
        .order_by(Student.full_name)).all()
    return [{"enrollment_id": e.id, "student_id": s.id, "student_name": s.full_name, "report": r} for e,s,r in rows]


@router.post("/activity-reports/sections/{section_id}")
def submit_reports(section_id: int, data: ReportSubmit, user: CurrentUser, db: Db):
    require_section(db, user, section_id)
    if db.get(Section, section_id) is None: raise HTTPException(404, "Section not found")
    valid = set(db.scalars(select(StudentEnrollment.id).join(Student, Student.id == StudentEnrollment.student_id).where(
        StudentEnrollment.section_id == section_id, StudentEnrollment.status == "active", Student.is_active.is_(True))).all())
    submitted = [x.enrollment_id for x in data.records]
    if len(set(submitted)) != len(submitted) or set(submitted) != valid: raise HTTPException(422, "Submit one report for every active student in the section")
    allowed = {"homework_status": {"completed", "partial", "not_completed", "not_assigned"}, "focus_level": {"excellent", "good", "needs_support"}, "participation": {"active", "moderate", "quiet"}}
    for item in data.records:
        for key, values in allowed.items():
            if getattr(item, key) not in values: raise HTTPException(422, f"Invalid {key}")
        enrollment = db.get(StudentEnrollment, item.enrollment_id)
        row = db.scalar(select(DailyActivityReport).where(DailyActivityReport.enrollment_id == enrollment.id, DailyActivityReport.report_date == data.report_date).with_for_update())
        values = item.model_dump(exclude={"enrollment_id"})
        if row is None:
            row = DailyActivityReport(enrollment_id=enrollment.id, academic_year_id=enrollment.academic_year_id, section_id=section_id,
                report_date=data.report_date, recorded_by_user_id=user.id, **values); db.add(row)
        else:
            for key, value in values.items(): setattr(row, key, value)
            row.recorded_by_user_id=user.id; row.updated_at=datetime.now(timezone.utc)
    db.commit()
    return {"saved": len(data.records)}


@router.get("/activity-reports")
def list_reports(user: CurrentUser, db: Db, report_date: date | None = None, student_id: int | None = None, section_id: int | None = None):
    q = select(DailyActivityReport, Student).join(StudentEnrollment, StudentEnrollment.id == DailyActivityReport.enrollment_id).join(Student, Student.id == StudentEnrollment.student_id)
    if report_date: q=q.where(DailyActivityReport.report_date == report_date)
    if student_id: q=q.where(Student.id == student_id)
    if section_id: q=q.where(DailyActivityReport.section_id == section_id)
    if user.role == "parent": q=q.where(Student.parent_id == parent_id(db,user))
    elif user.role == "teacher": q=q.where(DailyActivityReport.section_id.in_(select(TeacherAssignment.section_id).where(TeacherAssignment.teacher_id == teacher_id(db,user), TeacherAssignment.ended_at.is_(None))))
    elif user.role != "admin": raise HTTPException(403, "Reports unavailable")
    return [{**{c.name:getattr(r,c.name) for c in r.__table__.columns}, "student_id":s.id,"student_name":s.full_name} for r,s in db.execute(q.order_by(DailyActivityReport.report_date.desc(),Student.full_name)).all()]


@router.get("/curriculum")
def list_curriculum(user: CurrentUser, db: Db):
    q=select(CurriculumDocument)
    if user.role == "teacher":
        q=q.where(CurriculumDocument.class_id.in_(select(Section.class_id).join(TeacherAssignment,TeacherAssignment.section_id==Section.id).where(TeacherAssignment.teacher_id==teacher_id(db,user),TeacherAssignment.ended_at.is_(None))))
    elif user.role == "parent":
        pid=parent_id(db,user)
        q=q.where(CurriculumDocument.class_id.in_(select(Section.class_id).join(StudentEnrollment,StudentEnrollment.section_id==Section.id).join(Student,Student.id==StudentEnrollment.student_id).where(Student.parent_id==pid)))
    elif user.role != "admin": raise HTTPException(403,"Curriculum unavailable")
    return [{"id":d.id,"class_id":d.class_id,"academic_year_id":d.academic_year_id,"file_name":d.file_name,"content_type":d.content_type,"created_at":d.created_at,"download_url":f"/api/v1/curriculum/{d.id}/download"} for d in db.scalars(q.order_by(CurriculumDocument.academic_year_id.desc(),CurriculumDocument.class_id)).all()]


@router.post("/curriculum", status_code=201)
def upload_curriculum(data: CurriculumInput,user:AdminUser,db:Db):
    klass=db.get(Class,data.class_id)
    if klass is None or klass.academic_year_id != data.academic_year_id: raise HTTPException(422,"Class must belong to the selected academic year")
    try: raw=base64.b64decode(data.file_data,validate=True)
    except (binascii.Error,ValueError): raise HTTPException(422,"Invalid file data")
    if not raw or len(raw)>10*1024*1024: raise HTTPException(413,"File must be between 1 byte and 10 MB")
    safe=re.sub(r"[^A-Za-z0-9._-]","_",Path(data.file_name).name)[:255]
    folder=Path(__file__).resolve().parents[2]/"storage"/"curriculum"; folder.mkdir(parents=True,exist_ok=True)
    path=folder/f"{data.class_id}-{data.academic_year_id}-{uuid4().hex}-{safe}"; path.write_bytes(raw)
    row=db.scalar(select(CurriculumDocument).where(CurriculumDocument.class_id==data.class_id,CurriculumDocument.academic_year_id==data.academic_year_id))
    old_path = None
    if row is None: row=CurriculumDocument(class_id=data.class_id,academic_year_id=data.academic_year_id,file_name=safe,content_type=data.content_type,storage_path=str(path),uploaded_by_user_id=user.id);db.add(row)
    else:
        old_path=Path(row.storage_path); row.file_name=safe;row.content_type=data.content_type;row.storage_path=str(path);row.uploaded_by_user_id=user.id;row.updated_at=datetime.now(timezone.utc)
    db.commit();db.refresh(row)
    if old_path and old_path.exists(): old_path.unlink()
    return {"id":row.id,"file_name":row.file_name,"class_id":row.class_id,"academic_year_id":row.academic_year_id}


@router.get("/curriculum/{document_id}/download")
def download_curriculum(document_id:int,user:CurrentUser,db:Db):
    d=db.get(CurriculumDocument,document_id)
    if d is None: raise HTTPException(404,"Curriculum not found")
    if user.role=="teacher":
        if db.scalar(select(TeacherAssignment.id).join(Section,Section.id==TeacherAssignment.section_id).where(TeacherAssignment.teacher_id==teacher_id(db,user),Section.class_id==d.class_id,TeacherAssignment.ended_at.is_(None))) is None: raise HTTPException(404,"Curriculum not found")
    elif user.role=="parent":
        pid=parent_id(db,user)
        if db.scalar(select(StudentEnrollment.id).join(Student,Student.id==StudentEnrollment.student_id).join(Section,Section.id==StudentEnrollment.section_id).where(Student.parent_id==pid,Section.class_id==d.class_id,StudentEnrollment.academic_year_id==d.academic_year_id)) is None: raise HTTPException(404,"Curriculum not found")
    elif user.role!="admin": raise HTTPException(403,"Curriculum unavailable")
    return FileResponse(d.storage_path,filename=d.file_name,media_type=d.content_type)


@router.delete("/curriculum/{document_id}",status_code=204)
def delete_curriculum(document_id:int,user:AdminUser,db:Db):
    d=db.get(CurriculumDocument,document_id)
    if d is None: raise HTTPException(404,"Curriculum not found")
    path=Path(d.storage_path);db.delete(d);db.commit()
    if path.exists(): path.unlink()
    return None


@router.post("/announcements",status_code=201)
def create_announcement(data:AnnouncementInput,user:CurrentUser,db:Db):
    if data.target_type not in {"school","class","section"}: raise HTTPException(422,"Invalid announcement target")
    if data.target_type=="school":
        if user.role!="admin" or data.target_id is not None: raise HTTPException(403,"Only admins can create school announcements")
    elif data.target_type=="class":
        if user.role!="admin" or data.target_id is None or db.get(Class,data.target_id) is None: raise HTTPException(403,"Only admins can create class announcements")
    else:
        if data.target_id is None or db.get(Section,data.target_id) is None: raise HTTPException(404,"Section not found")
        require_section(db,user,data.target_id)
    row=Announcement(**data.model_dump(),created_by_user_id=user.id);db.add(row);db.flush()
    notify_parents(db,"announcement",row.id,target_parents(db,row.target_type,row.target_id));db.commit();db.refresh(row);return row


@router.get("/announcements")
def list_announcements(user:CurrentUser,db:Db):
    q=select(Announcement)
    if user.role=="parent":
        pid=parent_id(db,user)
        sections=select(StudentEnrollment.section_id).join(Student,Student.id==StudentEnrollment.student_id).where(Student.parent_id==pid)
        classes=select(Section.class_id).where(Section.id.in_(sections))
        q=q.where(or_(Announcement.target_type=="school",(Announcement.target_type=="class")&Announcement.target_id.in_(classes),(Announcement.target_type=="section")&Announcement.target_id.in_(sections)))
    elif user.role=="teacher":
        tid=teacher_id(db,user);sections=select(TeacherAssignment.section_id).where(TeacherAssignment.teacher_id==tid,TeacherAssignment.ended_at.is_(None));classes=select(Section.class_id).where(Section.id.in_(sections))
        q=q.where(or_(Announcement.target_type=="school",(Announcement.target_type=="class")&Announcement.target_id.in_(classes),(Announcement.target_type=="section")&Announcement.target_id.in_(sections)))
    elif user.role!="admin": raise HTTPException(403,"Announcements unavailable")
    return db.scalars(q.order_by(Announcement.created_at.desc())).all()


@router.post("/meetings",status_code=201)
def create_meeting(data:MeetingInput,user:AdminUser,db:Db):
    if data.target_type not in {"section","parent"}: raise HTTPException(422,"Target must be a section or parent")
    if data.target_type=="section" and db.get(Section,data.target_id) is None: raise HTTPException(404,"Section not found")
    if data.target_type=="parent" and db.get(Parent,data.target_id) is None: raise HTTPException(404,"Parent not found")
    if data.status not in {"scheduled","cancelled"}: raise HTTPException(422,"Invalid meeting status")
    row=Meeting(**data.model_dump(),created_by_user_id=user.id);db.add(row);db.flush()
    pids=target_parents(db,"section",row.target_id) if row.target_type=="section" else [row.target_id]
    notify_parents(db,"meeting",row.id,pids);db.commit();db.refresh(row);return row


@router.get("/meetings")
def list_meetings(user:CurrentUser,db:Db):
    q=select(Meeting)
    if user.role=="parent":
        pid=parent_id(db,user); sections=select(StudentEnrollment.section_id).join(Student,Student.id==StudentEnrollment.student_id).where(Student.parent_id==pid)
        q=q.where(or_((Meeting.target_type=="parent")&(Meeting.target_id==pid),(Meeting.target_type=="section")&Meeting.target_id.in_(sections)))
    elif user.role=="teacher":
        q=q.where(Meeting.target_type=="section",Meeting.target_id.in_(select(TeacherAssignment.section_id).where(TeacherAssignment.teacher_id==teacher_id(db,user),TeacherAssignment.ended_at.is_(None))))
    elif user.role!="admin": raise HTTPException(403,"Meetings unavailable")
    return db.scalars(q.order_by(Meeting.scheduled_at.desc())).all()


@router.put("/meetings/{meeting_id}")
def update_meeting(meeting_id:int,data:MeetingInput,user:AdminUser,db:Db):
    row=db.get(Meeting,meeting_id)
    if row is None: raise HTTPException(404,"Meeting not found")
    if data.target_type not in {"section","parent"} or data.status not in {"scheduled","cancelled"}: raise HTTPException(422,"Invalid meeting target or status")
    if data.target_type=="section" and db.get(Section,data.target_id) is None: raise HTTPException(404,"Section not found")
    if data.target_type=="parent" and db.get(Parent,data.target_id) is None: raise HTTPException(404,"Parent not found")
    old_targets=set(target_parents(db,"section",row.target_id) if row.target_type=="section" else [row.target_id])
    for key,value in data.model_dump().items(): setattr(row,key,value)
    row.updated_at=datetime.now(timezone.utc);db.flush()
    new_targets=set(target_parents(db,"section",row.target_id) if row.target_type=="section" else [row.target_id])
    notify_parents(db,"meeting",row.id,old_targets|new_targets,refresh=True);db.commit();db.refresh(row);return row


@router.get("/notifications")
def list_notifications(user:CurrentUser,db:Db):
    if user.role!="parent": raise HTTPException(403,"Notifications are available to parents")
    pid=parent_id(db,user)
    rows=db.execute(
        select(Notification,Announcement,Meeting,HomeMission,StudentBadge,BadgeDefinition,Student)
        .outerjoin(Announcement,(Notification.source_type=="announcement")&(Announcement.id==Notification.source_id))
        .outerjoin(Meeting,(Notification.source_type=="meeting")&(Meeting.id==Notification.source_id))
        .outerjoin(HomeMission,(Notification.source_type=="mission")&(HomeMission.id==Notification.source_id))
        .outerjoin(StudentBadge,(Notification.source_type=="badge")&(StudentBadge.id==Notification.source_id))
        .outerjoin(BadgeDefinition,BadgeDefinition.id==StudentBadge.badge_id)
        .outerjoin(StudentEnrollment,StudentEnrollment.id==StudentBadge.enrollment_id)
        .outerjoin(Student,Student.id==StudentEnrollment.student_id)
        .where(Notification.parent_id==pid)
        .order_by(Notification.created_at.desc())
    ).all()
    result=[]
    for n,a,m,hm,sb,bd,st in rows:
        if n.source_type=="announcement" and a is not None:
            result.append({"id":n.id,"source_type":n.source_type,"source_id":n.source_id,"is_read":n.is_read,"created_at":n.created_at,
                "title":a.title,"body":a.body,"scheduled_at":None,"status":None})
        elif n.source_type=="meeting" and m is not None:
            result.append({"id":n.id,"source_type":n.source_type,"source_id":n.source_id,"is_read":n.is_read,"created_at":n.created_at,
                "title":m.title,"body":m.details,"scheduled_at":m.scheduled_at,"status":m.status})
        elif n.source_type=="mission" and hm is not None:
            result.append({"id":n.id,"source_type":n.source_type,"source_id":n.source_id,"is_read":n.is_read,"created_at":n.created_at,
                "title":hm.title,"body":"New home mission from your teacher","scheduled_at":None,"status":hm.status})
        elif n.source_type=="badge" and sb is not None and bd is not None:
            child_name=st.full_name if st else "Your child"
            result.append({"id":n.id,"source_type":n.source_type,"source_id":n.source_id,"is_read":n.is_read,"created_at":n.created_at,
                "title":f"{child_name} earned {bd.name} {bd.icon}","body":bd.description,"scheduled_at":None,"status":None})
    return result


@router.put("/notifications/read-all")
def mark_all_notifications_read(user: CurrentUser, db: Db):
    if user.role != "parent":
        raise HTTPException(403, "Notifications are available to parents")
    pid = parent_id(db, user)
    rows = db.scalars(select(Notification).where(Notification.parent_id == pid, Notification.is_read.is_(False))).all()
    for row in rows:
        row.is_read = True
    db.commit()
    return {"updated": len(rows)}


@router.put("/notifications/{notification_id}/read")
def mark_notification_read(notification_id:int,user:CurrentUser,db:Db):
    if user.role!="parent": raise HTTPException(403,"Notifications are available to parents")
    row=db.scalar(select(Notification).where(Notification.id==notification_id,Notification.parent_id==parent_id(db,user)))
    if row is None: raise HTTPException(404,"Notification not found")
    row.is_read=True;db.commit();return {"id":row.id,"is_read":True}
