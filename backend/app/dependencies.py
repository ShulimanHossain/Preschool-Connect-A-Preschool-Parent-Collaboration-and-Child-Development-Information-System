from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.model import Authority, Parent, Teacher, User
from backend.app.security import decode_token

Db = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def _load_user(credentials: HTTPAuthorizationCredentials | None, db: Session, *, permit_password_change: bool = False) -> User:
    if credentials is None:
        raise HTTPException(401, "Bearer token required", headers={"WWW-Authenticate": "Bearer"})
    user = db.get(User, decode_token(credentials.credentials))
    if user is None or not user.is_active:
        raise HTTPException(401, "Invalid or inactive account", headers={"WWW-Authenticate": "Bearer"})
    if user.must_change_password and not permit_password_change:
        raise HTTPException(403, "Change your temporary password before accessing the system")
    return user


def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)], db: Db) -> User:
    return _load_user(credentials, db)


def password_change_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)], db: Db) -> User:
    return _load_user(credentials, db, permit_password_change=True)


CurrentUser = Annotated[User, Depends(current_user)]
PasswordChangeUser = Annotated[User, Depends(password_change_user)]


def require_role(*allowed: str):
    def check(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise HTTPException(403, "This account is not permitted to perform this operation")
        return user
    return check


AdminUser = Annotated[User, Depends(require_role("admin"))]
TeacherUser = Annotated[User, Depends(require_role("teacher"))]
ParentUser = Annotated[User, Depends(require_role("parent"))]
