import secrets
import re
import string

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.model import Authority, Parent, Student, Teacher, User
from backend.app.security import hash_password


def make_user_code(db: Session, role: str) -> str:
    prefix, separator = {"admin": ("ADM", "-"), "teacher": ("TCH", "_"), "parent": ("PAR", "_"), "student": ("STU", "_")}[role]
    pattern = re.compile(rf"{re.escape(prefix)}{re.escape(separator)}(\d+)")
    existing = db.scalars(select(User.user_code).where(User.role == role)).all()
    next_number = max((int(match.group(1)) for value in existing if (match := pattern.fullmatch(value))), default=0) + 1
    for number in range(next_number, next_number + 100):
        code = f"{prefix}{separator}{number:02d}"
        if db.scalar(select(User.id).where(User.user_code == code)) is None:
            return code
    raise HTTPException(503, "Could not generate a unique user ID")


def temporary_password() -> str:
    return f"{secrets.randbelow(10000):04d}"


def create_account(db: Session, role: str, data, *, creator_id: int | None = None):
    password = temporary_password()
    account = User(user_code=make_user_code(db, role), email=data.email.strip().lower(),
                   password_hash=hash_password(password), role=role, must_change_password=True)
    profile_cls = {"parent": Parent, "teacher": Teacher, "admin": Authority}[role]
    attrs = {"user_id": None, "full_name": data.full_name.strip(), "phone": data.phone}
    if role == "teacher":
        attrs["hire_date"] = data.hire_date
    if role == "admin":
        attrs["designation"] = data.designation or "Administrator"
    db.add(account)
    try:
        db.flush()
        attrs["user_id"] = account.id
        profile = profile_cls(**attrs)
        db.add(profile)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists") from exc
    db.refresh(account)
    db.refresh(profile)
    return account, profile, password


def create_student_user(db: Session) -> User:
    code = make_user_code(db, "student")
    account = User(
        user_code=code,
        email=f"{code.lower()}@student.local",
        password_hash=hash_password(temporary_password()),
        role="student",
        must_change_password=False,
        is_active=True,
    )
    db.add(account)
    db.flush()
    return account


def profile_for(db: Session, user: User):
    profile = {"parent": Parent, "teacher": Teacher, "admin": Authority, "student": Student}[user.role]
    return db.scalar(select(profile).where(profile.user_id == user.id))
