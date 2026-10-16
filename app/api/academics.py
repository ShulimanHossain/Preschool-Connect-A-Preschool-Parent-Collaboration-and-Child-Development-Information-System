from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.dependencies import AuthorityUser, CurrentUser, Db
from app.models import AcademicSession, Student, StudentEnrollment, StudentParentRelationship
from app.schemas.api import EnrollmentInput, EnrollmentRead, SessionInput, SessionRead
from app.services.records import delete_record, save_record

router = APIRouter(tags=["academic sessions and enrollments"])
sessions = APIRouter(prefix="/academic-sessions")
enrollments = APIRouter(prefix="/enrollments")


@sessions.get("", response_model=list[SessionRead])
def list_sessions(user: CurrentUser, db: Db):
    return db.scalars(select(AcademicSession).order_by(AcademicSession.start_date.desc())).all()


@sessions.post("", response_model=SessionRead, status_code=status.HTTP_201_CREATED)
def create_session(data: SessionInput, user: AuthorityUser, db: Db):
    return save_record(db, AcademicSession, data.model_dump(), conflict="Academic session name already exists")


@sessions.put("/{session_id}", response_model=SessionRead)
def update_session(session_id: int, data: SessionInput, user: AuthorityUser, db: Db):
    record = db.get(AcademicSession, session_id)
    if record is None:
        raise HTTPException(404, "Academic session not found")
    return save_record(db, AcademicSession, data.model_dump(), record=record, conflict="Session name conflicts or existing enrollment prevents this change")


@sessions.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int, user: AuthorityUser, db: Db):
    record = db.get(AcademicSession, session_id)
    if record is None:
        raise HTTPException(404, "Academic session not found")
    delete_record(db, record, "Academic session has enrollments and cannot be deleted")
    return None


def _enrollment_query(db, user):
    if user.authority is not None:
        return select(StudentEnrollment)
    if user.parent is not None:
        return select(StudentEnrollment).join(StudentParentRelationship, StudentParentRelationship.student_id == StudentEnrollment.student_id).where(StudentParentRelationship.parent_id == user.parent.id)
    if user.teacher is not None:
        raise HTTPException(403, "No teacher-to-student permission assignments exist in this database")
    raise HTTPException(403, "Enrollment records are not available to this account")


@enrollments.get("", response_model=list[EnrollmentRead])
def list_enrollments(user: CurrentUser, db: Db):
    return db.scalars(_enrollment_query(db, user).order_by(StudentEnrollment.id)).unique().all()


@enrollments.get("/{enrollment_id}", response_model=EnrollmentRead)
def get_enrollment(enrollment_id: int, user: CurrentUser, db: Db):
    record = db.scalar(_enrollment_query(db, user).where(StudentEnrollment.id == enrollment_id))
    if record is None:
        raise HTTPException(404, "Enrollment not found")
    return record


@enrollments.post("", response_model=EnrollmentRead, status_code=status.HTTP_201_CREATED)
def create_enrollment(data: EnrollmentInput, user: AuthorityUser, db: Db):
    if db.get(Student, data.student_id) is None:
        raise HTTPException(404, "Student not found")
    return save_record(db, StudentEnrollment, data.model_dump(), conflict="Enrollment conflicts or academic session was not found")


@enrollments.put("/{enrollment_id}", response_model=EnrollmentRead)
def update_enrollment(enrollment_id: int, data: EnrollmentInput, user: AuthorityUser, db: Db):
    record = db.get(StudentEnrollment, enrollment_id)
    if record is None:
        raise HTTPException(404, "Enrollment not found")
    if db.get(Student, data.student_id) is None:
        raise HTTPException(404, "Student not found")
    return save_record(db, StudentEnrollment, data.model_dump(), record=record, touch=True, conflict="Enrollment conflicts or academic session was not found")


router.include_router(sessions)
router.include_router(enrollments)
