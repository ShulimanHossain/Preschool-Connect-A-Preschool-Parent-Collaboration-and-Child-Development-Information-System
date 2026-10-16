from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.dependencies import AuthorityUser, CurrentUser, Db, roles_for
from app.models import Student, StudentParent, StudentParentRelationship
from app.schemas.api import StudentInput, StudentRead
from app.services.records import save_record

router = APIRouter(prefix="/students", tags=["students"])


def _query_visible_students(db, user):
    roles = roles_for(db, user.id)
    if "authority" in roles:
        return select(Student)
    if "parent" in roles:
        parent_id = db.scalar(select(StudentParent.id).where(StudentParent.user_id == user.id))
        return select(Student).join(StudentParentRelationship).where(StudentParentRelationship.parent_id == parent_id)
    if "teacher" in roles:
        raise HTTPException(403, "No teacher-to-student permission assignments exist in this database")
    raise HTTPException(403, "Student records are not available to this account")


@router.get("", response_model=list[StudentRead])
def list_students(user: CurrentUser, db: Db, include_inactive: bool = Query(False)):
    query = _query_visible_students(db, user)
    if "authority" in roles_for(db, user.id) and not include_inactive:
        query = query.where(Student.is_active.is_(True))
    return db.scalars(query.order_by(Student.id)).unique().all()


@router.get("/{student_id}", response_model=StudentRead)
def get_student(student_id: int, user: CurrentUser, db: Db):
    student = db.scalar(_query_visible_students(db, user).where(Student.id == student_id))
    if student is None:
        raise HTTPException(404, "Student not found")
    return student


@router.post("", response_model=StudentRead, status_code=status.HTTP_201_CREATED)
def create_student(data: StudentInput, user: AuthorityUser, db: Db):
    return save_record(db, Student, data.model_dump())


@router.put("/{student_id}", response_model=StudentRead)
def update_student(student_id: int, data: StudentInput, user: AuthorityUser, db: Db):
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(404, "Student not found")
    return save_record(db, Student, data.model_dump(), record=student, touch=True)


@router.post("/{student_id}/archive", response_model=StudentRead)
def archive_student(student_id: int, user: AuthorityUser, db: Db):
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(404, "Student not found")
    return save_record(db, Student, {"is_active": False}, record=student, touch=True)
