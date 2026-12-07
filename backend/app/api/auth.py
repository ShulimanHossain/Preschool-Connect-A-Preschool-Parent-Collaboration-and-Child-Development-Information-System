from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import or_, select

from backend.app.dependencies import CurrentUser, Db, PasswordChangeUser
from backend.app.model import User
from backend.app.schemas.api import Login, Me, PasswordUpdate, Token, UserRead
from backend.app.security import create_token, hash_password, verify_password
from backend.app.service.accounts import profile_for

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=Token)
def login(data: Login, db: Db):
    user = db.scalar(select(User).where(or_(User.email == data.identifier, User.user_code == data.identifier)))
    if user is None or not user.is_active or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email, user ID, or password", headers={"WWW-Authenticate": "Bearer"})
    token, duration = create_token(user.id)
    return Token(access_token=token, expires_in=duration, role=user.role, must_change_password=user.must_change_password)


class DemoLogin(BaseModel):
    role: Literal["admin", "teacher", "parent"]


@router.post("/demo-login", response_model=Token)
def demo_login(data: DemoLogin, db: Db):
    user = db.scalar(
        select(User)
        .where(User.role == data.role, User.is_active.is_(True))
        .order_by(User.must_change_password.asc(), User.id.asc())
    )
    if user is None:
        raise HTTPException(404, f"No active {data.role} account available for demo")
    token, duration = create_token(user.id)
    return Token(access_token=token, expires_in=duration, role=user.role, must_change_password=user.must_change_password)


@router.get("/me", response_model=Me)
def me(user: CurrentUser, db: Db):
    return {"user": user, "profile": profile_for(db, user)}


@router.put("/password", response_model=UserRead)
def update_password(data: PasswordUpdate, user: PasswordChangeUser, db: Db):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    if data.current_password == data.new_password:
        raise HTTPException(422, "New password must be different")
    user.password_hash = hash_password(data.new_password)
    user.must_change_password = False
    user.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    return user
