from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import aliased
from datetime import datetime, timezone

from backend.app.dependencies import AdminUser, CurrentUser, Db
from backend.app.model import (AcademicYear, Attendance, Class, DailyActivityReport, Parent, Section,
                               Student, StudentEnrollment, Teacher, TeacherAssignment, User)
from backend.app.schemas.api import StudentInput, StudentRead
from backend.app.service.accounts import create_student_user

router = APIRouter(prefix="/students", tags=["students"])


def visible_students_query(db, user):
    if user.role == "admin":
        return select(Student)
    if user.role == "parent":
        parent = db.scalar(select(Parent).where(Parent.user_id == user.id))
        return select(Student).where(Student.parent_id == parent.id)
    if user.role == "teacher":
        teacher = db.scalar(select(Teacher).where(Teacher.user_id == user.id))
        return (select(Student).join(StudentEnrollment, StudentEnrollment.student_id == Student.id)
                .join(TeacherAssignment, TeacherAssignment.section_id == StudentEnrollment.section_id)
                .where(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.ended_at.is_(None), StudentEnrollment.status == "active"))
    raise HTTPException(403, "Students are not available to this account")


@router.get("", response_model=list[StudentRead])
def list_students(user: CurrentUser, db: Db, include_inactive: bool = Query(False)):
    base_students = visible_students_query(db, user)
    if not include_inactive:
        base_students = base_students.where(Student.is_active.is_(True))
    sub = base_students.subquery()
    StudentUser = aliased(User)
    ParentUser = aliased(User)
    rows = db.execute(
        select(Student, Parent, ParentUser, StudentUser)
        .join(sub, sub.c.id == Student.id)
        .join(Parent, Parent.id == Student.parent_id)
        .join(ParentUser, ParentUser.id == Parent.user_id)
        .outerjoin(StudentUser, StudentUser.id == Student.user_id)
        .order_by(Student.full_name, Student.id)
    ).unique().all()
    return [
        {
            "id": student.id,
            "user_id": student.user_id,
            "student_user_code": student_user.user_code if student_user else None,
            "parent_id": student.parent_id,
            "parent_name": parent.full_name,
            "parent_email": parent_user.email,
            "parent_phone": parent.phone,
            "full_name": student.full_name,
            "date_of_birth": student.date_of_birth,
            "admission_date": student.admission_date,
            "is_active": student.is_active,
        }
        for student, parent, parent_user, student_user in rows
    ]


def serialize_student_summary(db, student: Student, parent: Parent, account: User, student_user: User | None = None):
    enrollment_row = db.execute(
        select(StudentEnrollment, Section, Class, AcademicYear)
        .join(Section, Section.id == StudentEnrollment.section_id)
        .join(Class, Class.id == Section.class_id)
        .join(AcademicYear, AcademicYear.id == StudentEnrollment.academic_year_id)
        .where(StudentEnrollment.student_id == student.id)
        .order_by(StudentEnrollment.academic_year_id.desc(), StudentEnrollment.id.desc())
    ).first()
    current_enrollment = None
    if enrollment_row is not None:
        enrollment, section, klass, year = enrollment_row
        current_enrollment = {
            "enrollment_id": enrollment.id,
            "academic_year_id": year.id,
            "year_name": year.year_name,
            "class_id": klass.id,
            "class_name": klass.class_name,
            "section_id": section.id,
            "section_name": section.section_name,
            "enrollment_date": enrollment.enrollment_date,
            "status": enrollment.status,
        }
    return {
        "id": student.id,
        "user_id": student.user_id,
        "student_user_code": student_user.user_code if student_user else None,
        "full_name": student.full_name,
        "date_of_birth": student.date_of_birth,
        "admission_date": student.admission_date,
        "is_active": student.is_active,
        "parent_id": parent.id,
        "parent_user_id": account.id,
        "parent_user_code": account.user_code,
        "parent_name": parent.full_name,
        "parent_email": account.email,
        "parent_phone": parent.phone,
        "current_enrollment": current_enrollment,
    }


@router.get("/search")
def search_students(user: AdminUser, db: Db, q: str = Query(default="")):
    term = q.strip()
    StudentUser = aliased(User)
    query = (
        select(Student, Parent, User, StudentUser)
        .join(Parent, Parent.id == Student.parent_id)
        .join(User, User.id == Parent.user_id)
        .outerjoin(StudentUser, StudentUser.id == Student.user_id)
    )
    if term:
        conditions = [
            User.user_code == term.upper(),
            StudentUser.user_code == term.upper(),
            func.lower(User.email) == term.lower(),
            User.email.ilike(f"%{term}%"),
            Student.full_name.ilike(f"%{term}%"),
        ]
        if term.isdigit():
            conditions.append(Student.user_id == int(term))
        query = query.where(or_(*conditions))
    rows = db.execute(query.order_by(Student.full_name, Student.id)).all()
    return [serialize_student_summary(db, student, parent, account, student_user) for student, parent, account, student_user in rows]


@router.get("/by-class")
def students_by_class(
    user: AdminUser,
    db: Db,
    class_id: int = Query(gt=0),
    section_id: int | None = Query(default=None, gt=0),
):
    StudentUser = aliased(User)
    ParentUser = aliased(User)
    q = (
        select(Student, StudentUser, Parent, ParentUser, Section)
        .join(StudentEnrollment, StudentEnrollment.student_id == Student.id)
        .join(Section, Section.id == StudentEnrollment.section_id)
        .join(Parent, Parent.id == Student.parent_id)
        .join(ParentUser, ParentUser.id == Parent.user_id)
        .outerjoin(StudentUser, StudentUser.id == Student.user_id)
        .where(
            Section.class_id == class_id,
            StudentEnrollment.status == "active",
            Student.is_active.is_(True),
        )
    )
    if section_id is not None:
        q = q.where(Section.id == section_id)
    rows = db.execute(q.order_by(Section.section_name, Student.full_name, Student.id)).all()
    return [
        {
            "id": student.id,
            "student_user_code": student_user.user_code if student_user else None,
            "full_name": student.full_name,
            "section_id": section.id,
            "section_name": section.section_name,
            "parent_name": parent.full_name,
            "parent_email": parent_user.email,
            "parent_phone": parent.phone,
        }
        for student, student_user, parent, parent_user, section in rows
    ]


@router.get("/{student_id}/details")
def get_student_details(student_id: int, user: AdminUser, db: Db):
    StudentUser = aliased(User)
    row = db.execute(
        select(Student, Parent, User, StudentUser)
        .join(Parent, Parent.id == Student.parent_id)
        .join(User, User.id == Parent.user_id)
        .outerjoin(StudentUser, StudentUser.id == Student.user_id)
        .where(Student.id == student_id)
    ).first()
    if row is None:
        raise HTTPException(404, "Student not found")
    student, parent, account, student_user = row
    attendance_rows = db.execute(
        select(Attendance, Section, Class, AcademicYear)
        .join(StudentEnrollment, StudentEnrollment.id == Attendance.enrollment_id)
        .join(Section, Section.id == Attendance.section_id)
        .join(Class, Class.id == Section.class_id)
        .join(AcademicYear, AcademicYear.id == Attendance.academic_year_id)
        .where(StudentEnrollment.student_id == student.id)
        .order_by(Attendance.attendance_date.desc(), Attendance.id.desc())
    ).all()
    report_rows = db.execute(
        select(DailyActivityReport, Section, Class, AcademicYear)
        .join(StudentEnrollment, StudentEnrollment.id == DailyActivityReport.enrollment_id)
        .join(Section, Section.id == DailyActivityReport.section_id)
        .join(Class, Class.id == Section.class_id)
        .join(AcademicYear, AcademicYear.id == DailyActivityReport.academic_year_id)
        .where(StudentEnrollment.student_id == student.id)
        .order_by(DailyActivityReport.report_date.desc(), DailyActivityReport.id.desc())
    ).all()
    return {
        "student": serialize_student_summary(db, student, parent, account, student_user),
        "attendance_history": [
            {
                "id": att.id,
                "attendance_date": att.attendance_date,
                "status": att.status,
                "remarks": att.remarks,
                "year_name": year.year_name,
                "class_name": klass.class_name,
                "section_name": section.section_name,
            }
            for att, section, klass, year in attendance_rows
        ],
        "teacher_remarks": [
            {
                "id": rep.id,
                "report_date": rep.report_date,
                "homework_status": rep.homework_status,
                "focus_level": rep.focus_level,
                "participation": rep.participation,
                "remarks": rep.remarks,
                "year_name": year.year_name,
                "class_name": klass.class_name,
                "section_name": section.section_name,
            }
            for rep, section, klass, year in report_rows
        ],
    }


@router.get("/{student_id}", response_model=StudentRead)
def get_student(student_id: int, user: CurrentUser, db: Db):
    student = db.scalar(visible_students_query(db, user).where(Student.id == student_id))
    if student is None:
        raise HTTPException(404, "Student not found")
    return student


@router.post("", response_model=StudentRead, status_code=status.HTTP_201_CREATED)
def create_student(data: StudentInput, user: AdminUser, db: Db):
    if db.get(Parent, data.parent_id) is None:
        raise HTTPException(404, "Parent not found")
    payload = data.model_dump()
    if payload.get("user_id") is None:
        payload["user_id"] = create_student_user(db).id
    student = Student(**payload)
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


@router.put("/{student_id}", response_model=StudentRead)
def update_student(student_id: int, data: StudentInput, user: AdminUser, db: Db):
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(404, "Student not found")
    if db.get(Parent, data.parent_id) is None:
        raise HTTPException(404, "Parent not found")
    for key, value in data.model_dump().items():
        setattr(student, key, value)
    student.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(student)
    return student


@router.post("/{student_id}/archive", response_model=StudentRead)
def archive_student(student_id: int, user: AdminUser, db: Db):
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(404, "Student not found")
    student.is_active = False
    student.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(student)
    return student
