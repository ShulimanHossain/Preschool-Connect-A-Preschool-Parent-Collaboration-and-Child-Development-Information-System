from datetime import date, datetime, timezone
import logging

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import aliased

from backend.app.dependencies import AdminUser, CurrentUser, Db
from backend.app.model import (AcademicYear, Attendance, AttendanceAudit, Class, Parent, Section, Student,
                               StudentEnrollment, Teacher, TeacherAssignment, User)
from backend.app.schemas.api import AttendanceAuditRead, AttendanceRead, AttendanceSubmit
from backend.app.service.rewards import evaluate_badges

logger = logging.getLogger(__name__)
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
    entries = db.execute(
        select(StudentEnrollment, Student, User)
        .join(Student, Student.id == StudentEnrollment.student_id)
        .outerjoin(User, User.id == Student.user_id)
        .where(StudentEnrollment.section_id == section_id, StudentEnrollment.status == "active", Student.is_active.is_(True))
        .order_by(Student.full_name)
    ).all()
    date_value = attendance_date
    existing = {}
    if date_value:
        existing = {record.enrollment_id: record for record in db.scalars(select(Attendance).where(
            Attendance.section_id == section_id, Attendance.attendance_date == date_value)).all()}
    return [
        {
            "enrollment_id": enrollment.id,
            "student_id": student.id,
            "student_user_id": student.user_id,
            "student_user_code": student_user.user_code if student_user else None,
            "student_name": student.full_name,
            "attendance": existing.get(enrollment.id),
        }
        for enrollment, student, student_user in entries
    ]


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
    for row in rows:
        try:
            evaluate_badges(db, row.enrollment_id)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Badge evaluation failed for enrollment %s", row.enrollment_id)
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


@router.get("/history/section/{section_id}")
def section_attendance_summary(section_id: int, user: CurrentUser, db: Db):
    if db.get(Section, section_id) is None:
        raise HTTPException(404, "Section not found")
    ensure_section_access(db, user, section_id)
    rows = db.execute(
        select(
            Student.id,
            Student.user_id,
            User.user_code.label("student_user_code"),
            Student.full_name,
            func.coalesce(func.sum(case((Attendance.status == "present", 1), else_=0)), 0).label("total_present"),
            func.coalesce(func.sum(case((Attendance.status == "absent", 1), else_=0)), 0).label("total_absent"),
            func.coalesce(func.sum(case((Attendance.status == "late", 1), else_=0)), 0).label("total_late"),
        )
        .join(StudentEnrollment, StudentEnrollment.student_id == Student.id)
        .outerjoin(User, User.id == Student.user_id)
        .outerjoin(Attendance, Attendance.enrollment_id == StudentEnrollment.id)
        .where(StudentEnrollment.section_id == section_id, StudentEnrollment.status == "active", Student.is_active.is_(True))
        .group_by(Student.id, Student.user_id, User.user_code, Student.full_name)
        .order_by(Student.full_name, Student.id)
    ).all()
    return [
        {
            "student_id": row.id,
            "student_user_id": row.user_id,
            "student_user_code": row.student_user_code,
            "student_name": row.full_name,
            "total_present": int(row.total_present),
            "total_absent": int(row.total_absent),
            "total_late": int(row.total_late),
        }
        for row in rows
    ]


@router.get("/history/student")
def student_attendance_history(user: CurrentUser, db: Db, q: str = Query(min_length=1)):
    if user.role not in {"admin", "teacher"}:
        raise HTTPException(403, "Attendance history is available to teachers and admins")
    term = q.strip()
    StudentUser = aliased(User)
    conditions = [
        User.user_code == term.upper(),
        StudentUser.user_code == term.upper(),
        func.lower(User.email) == term.lower(),
        User.email.ilike(f"%{term}%"),
    ]
    if term.isdigit():
        conditions.append(Student.user_id == int(term))

    student_query = (
        select(Student, Parent, User, StudentUser)
        .join(Parent, Parent.id == Student.parent_id)
        .join(User, User.id == Parent.user_id)
        .outerjoin(StudentUser, StudentUser.id == Student.user_id)
        .where(or_(*conditions))
    )
    if user.role == "teacher":
        teacher = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
        student_query = (
            student_query.join(StudentEnrollment, StudentEnrollment.student_id == Student.id)
            .join(TeacherAssignment, TeacherAssignment.section_id == StudentEnrollment.section_id)
            .where(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.ended_at.is_(None), StudentEnrollment.status == "active")
        )

    matches = db.execute(student_query.order_by(Student.full_name, Student.id)).unique().all()
    if not matches:
        raise HTTPException(404, "No matching student found")

    results = []
    for student, parent, account, student_user in matches:
        records = db.execute(
            select(Attendance, Section, Class, AcademicYear)
            .join(StudentEnrollment, StudentEnrollment.id == Attendance.enrollment_id)
            .join(Section, Section.id == Attendance.section_id)
            .join(Class, Class.id == Section.class_id)
            .join(AcademicYear, AcademicYear.id == Attendance.academic_year_id)
            .where(StudentEnrollment.student_id == student.id)
            .order_by(Attendance.attendance_date.desc(), Attendance.id.desc())
        ).all()
        results.append({
            "student": {
                "id": student.id,
                "user_id": student.user_id,
                "student_user_code": student_user.user_code if student_user else None,
                "full_name": student.full_name,
                "parent_id": parent.id,
                "parent_user_code": account.user_code,
                "parent_email": account.email,
            },
            "records": [
                {
                    "attendance_date": att.attendance_date,
                    "status": att.status,
                    "remarks": att.remarks,
                    "year_name": year.year_name,
                    "class_name": klass.class_name,
                    "section_name": section.section_name,
                }
                for att, section, klass, year in records
            ],
        })
    return results
