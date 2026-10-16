from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Authority, StudentParent, Teacher, User
from app.security import decode_token

Db = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)], db: Db) -> User:
    if credentials is None:
        raise HTTPException(401, "Bearer token required", headers={"WWW-Authenticate": "Bearer"})
    user_id = decode_token(credentials.credentials)
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(401, "Invalid or inactive account", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def roles_for(db: Session, user_id: int) -> list[str]:
    roles = []
    for label, model in (("parent", StudentParent), ("teacher", Teacher), ("authority", Authority)):
        if db.scalar(select(model.id).where(model.user_id == user_id)) is not None:
            roles.append(label)
    return roles


def require_role(*allowed: str):
    def check(user: CurrentUser, db: Db) -> User:
        if not set(roles_for(db, user.id)).intersection(allowed):
            raise HTTPException(403, "This account is not permitted to perform this operation")
        return user
    return check


AuthorityUser = Annotated[User, Depends(require_role("authority"))]
