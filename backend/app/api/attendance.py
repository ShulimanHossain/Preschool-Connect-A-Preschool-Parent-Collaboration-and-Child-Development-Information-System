from datetime import date, datetime, timezone

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from backend.app.dependencies import AdminUser, CurrentUser, Db
from backend.app.model import (AcademicYear, Attendance, AttendanceAudit, Class, Parent, Section, Student,
                               StudentEnrollment, Teacher, TeacherAssignment)
from backend.app.schemas.api import AttendanceAuditRead, AttendanceRead, AttendanceSubmit

router = APIRouter(prefix="/attendance", tags=["attendance"])


def ensure_section_access(db, user, section_id: int):
    if user.role == "admin": return
    if user.role != "teacher": raise HTTPException(403, "Only teachers and admins can manage attendance")
    teacher = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
    assigned = db.scalar(select(TeacherAssignment.id).where(TeacherAssignment.teacher_id == teacher.id,
        TeacherAssignment.section_id == section_id, TeacherAssignment.ended_at.is_(None)))
    if assigned is None: raise HTTPException(403, "You are not the currently assigned teacher for this section")


@router.get("/sections/{section_id}/roster")
def section_roster(section_id: int, user: CurrentUser, db: Db, attendance_date: date | None = None):
    section = db.get(Section, section_id)
    if section is None: raise HTTPException(404, "Section not found")
    if user.role == "teacher": ensure_section_access(db, user, section_id)
    elif user.role != "admin": raise HTTPException(403, "Attendance roster is available to teachers and admins")
    entries = db.execute(select(StudentEnrollment, Student).join(Student, Student.id == StudentEnrollment.student_id)
        .where(StudentEnrollment.section_id == section_id, StudentEnrollment.status == "active", Student.is_active.is_(True))
        .order_by(Student.full_name)).all()
    date_value = attendance_date
    existing = {}
    if date_value:
        existing = {record.enrollment_id: record for record in db.scalars(select(Attendance).where(
            Attendance.section_id == section_id, Attendance.attendance_date == date_value)).all()}
    return [{"enrollment_id": enrollment.id, "student_id": student.id, "student_name": student.full_name,
             "attendance": existing.get(enrollment.id)} for enrollment, student in entries]


@router.post("/sections/{section_id}", response_model=list[AttendanceRead])
def submit_attendance(section_id: int, data: AttendanceSubmit, user: CurrentUser, db: Db):
    ensure_section_access(db, user, section_id)
    section = db.get(Section, section_id)
    if section is None: raise HTTPException(404, "Section not found")
    roster_ids = set(db.scalars(select(StudentEnrollment.id).join(Student, Student.id == StudentEnrollment.student_id)
        .where(StudentEnrollment.section_id == section_id, StudentEnrollment.status == "active", Student.is_active.is_(True))).all())
    submitted = [record.enrollment_id for record in data.records]
    if len(set(submitted)) != len(submitted): raise HTTPException(422, "Each student can appear only once")
    if set(submitted) != roster_ids: raise HTTPException(422, "Submit exactly one status for every active student in the section")
    rows = []
    try:
        for entry in data.records:
            enrollment = db.get(StudentEnrollment, entry.enrollment_id)
            record = db.scalar(select(Attendance).where(Attendance.enrollment_id == enrollment.id,
                Attendance.attendance_date == data.attendance_date).with_for_update())
            if record is None:
                record = Attendance(enrollment_id=enrollment.id, academic_year_id=enrollment.academic_year_id,
                    section_id=section_id, attendance_date=data.attendance_date, status=entry.status, remarks=entry.remarks,
                    recorded_by_user_id=user.id)
                db.add(record); db.flush()
                audit = AttendanceAudit(attendance_id=record.id, action_type="created", old_status=None,
                    new_status=entry.status, old_remarks=None, new_remarks=entry.remarks, changed_by_user_id=user.id)
            else:
                old_status, old_remarks = record.status, record.remarks
                record.status, record.remarks = entry.status, entry.remarks
                record.last_modified_by_user_id = user.id
                record.updated_at = datetime.now(timezone.utc)
                audit = AttendanceAudit(attendance_id=record.id, action_type="updated", old_status=old_status,
                    new_status=entry.status, old_remarks=old_remarks, new_remarks=entry.remarks, changed_by_user_id=user.id)
            db.add(audit); rows.append(record)
        db.commit()
    except Exception:
        db.rollback(); raise
    for row in rows: db.refresh(row)
    return rows


@router.get("", response_model=list[AttendanceRead])
def list_attendance(user: CurrentUser, db: Db, academic_year_id: int | None = None,
                    class_id: int | None = None, section_id: int | None = None, attendance_date: date | None = None):
    q = select(Attendance)
    if academic_year_id is not None: q = q.where(Attendance.academic_year_id == academic_year_id)
    if section_id is not None: q = q.where(Attendance.section_id == section_id)
    if class_id is not None: q = q.join(Section, Section.id == Attendance.section_id).where(Section.class_id == class_id)
    if attendance_date is not None: q = q.where(Attendance.attendance_date == attendance_date)
    if user.role == "parent":
        parent = db.scalar(select(Parent).where(Parent.user_id == user.id))
        q = q.join(StudentEnrollment, StudentEnrollment.id == Attendance.enrollment_id).join(Student, Student.id == StudentEnrollment.student_id).where(Student.parent_id == parent.id)
    elif user.role == "teacher":
        teacher = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
        q = q.join(TeacherAssignment, TeacherAssignment.section_id == Attendance.section_id).where(
            TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.ended_at.is_(None))
    elif user.role != "admin":
        raise HTTPException(403, "Attendance is unavailable to this account")
    return db.scalars(q.order_by(Attendance.attendance_date.desc(), Attendance.id)).unique().all()


@router.get("/{attendance_id}/audit", response_model=list[AttendanceAuditRead])
def attendance_audit(attendance_id: int, user: CurrentUser, db: Db):
    record = db.get(Attendance, attendance_id)
    if record is None: raise HTTPException(404, "Attendance record not found")
    if user.role == "parent":
        parent = db.scalar(select(Parent).where(Parent.user_id == user.id))
        student_id = db.scalar(select(StudentEnrollment.student_id).where(StudentEnrollment.id == record.enrollment_id))
        student = db.get(Student, student_id)
        if student.parent_id != parent.id: raise HTTPException(404, "Attendance record not found")
    elif user.role == "teacher":
        ensure_section_access(db, user, record.section_id)
    elif user.role != "admin": raise HTTPException(403, "Attendance is unavailable to this account")
    return db.scalars(select(AttendanceAudit).where(AttendanceAudit.attendance_id == attendance_id).order_by(AttendanceAudit.changed_at)).all()
