from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from datetime import datetime, timezone

from backend.app.dependencies import AdminUser, CurrentUser, Db
from backend.app.model import Parent, Section, Student, StudentEnrollment, Teacher, TeacherAssignment
from backend.app.schemas.api import StudentInput, StudentRead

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
    query = visible_students_query(db, user)
    if not include_inactive:
        query = query.where(Student.is_active.is_(True))
    return db.scalars(query.order_by(Student.full_name, Student.id)).unique().all()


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
    student = Student(**data.model_dump())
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
