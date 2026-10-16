from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import roles_for
from app.models import Authority, StudentParent, Teacher, User
from app.schemas.api import ParentRegistration
from app.security import hash_password


def register_parent(db: Session, data: ParentRegistration) -> User:
    user = User(email=data.email, password_hash=hash_password(data.password))
    db.add(StudentParent(full_name=data.full_name, phone=data.phone, user=user))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists") from exc
    db.refresh(user)
    return user


def profile_data(db: Session, user: User) -> dict:
    return {
        "user": user,
        "roles": roles_for(db, user.id),
        "parent": db.scalar(select(StudentParent).where(StudentParent.user_id == user.id)),
        "teacher": db.scalar(select(Teacher).where(Teacher.user_id == user.id)),
        "authority": db.scalar(select(Authority).where(Authority.user_id == user.id)),
    }
