from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.dependencies import AuthorityUser, Db
from app.models import Teacher, User
from app.schemas.api import TeacherCreate, TeacherRead
from app.security import hash_password

router = APIRouter(prefix="/staff", tags=["staff"])


@router.post("/teachers", response_model=TeacherRead, status_code=status.HTTP_201_CREATED)
def create_teacher(data: TeacherCreate, user: AuthorityUser, db: Db):
    now = datetime.now(timezone.utc)
    account = User(
        email=data.email,
        password_hash=hash_password(data.password),
        created_at=now,
        updated_at=now,
    )
    profile = Teacher(
        full_name=data.full_name,
        phone=data.phone,
        hire_date=data.hire_date,
        user=account,
    )
    db.add(profile)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists") from exc
    db.refresh(profile)
    return profile
