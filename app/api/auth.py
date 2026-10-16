from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.dependencies import CurrentUser, Db, roles_for
from app.models import User
from app.schemas.api import Login, Me, ParentRegistration, PasswordUpdate, Token
from app.security import create_token, hash_password, verify_password
from app.services.accounts import profile_data, register_parent

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register/parent", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(data: ParentRegistration, db: Db):
    try:
        create_token(0)  # Validate secret configuration before committing an account.
    except RuntimeError as exc:
        raise HTTPException(503, "Authentication is not configured") from exc
    user = register_parent(db, data)
    token, duration = create_token(user.id)
    return Token(access_token=token, expires_in=duration, roles=["parent"])


@router.post("/login", response_model=Token)
def login(data: Login, db: Db):
    user = db.scalar(select(User).where(User.email == data.email.strip().lower()))
    if user is None or not user.is_active or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password", headers={"WWW-Authenticate": "Bearer"})
    roles = roles_for(db, user.id)
    if not roles:
        raise HTTPException(403, "Account has no assigned profile")
    try:
        token, duration = create_token(user.id)
    except RuntimeError as exc:
        raise HTTPException(503, "Authentication is not configured") from exc
    return Token(access_token=token, expires_in=duration, roles=roles)


@router.get("/me", response_model=Me)
def me(user: CurrentUser, db: Db):
    return profile_data(db, user)


@router.put("/password", status_code=status.HTTP_204_NO_CONTENT)
def update_password(data: PasswordUpdate, user: CurrentUser, db: Db):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(data.new_password)
    user.updated_at = datetime.now(timezone.utc)
    db.commit()
    return None
