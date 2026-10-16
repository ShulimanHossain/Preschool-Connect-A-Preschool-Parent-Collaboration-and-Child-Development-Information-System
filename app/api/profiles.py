from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.dependencies import AuthorityUser, CurrentUser, Db, roles_for
from app.models import Authority, StudentParent, Teacher
from app.schemas.api import AuthorityRead, ParentRead, ProfileUpdate, TeacherRead

router = APIRouter(prefix="/profiles", tags=["profiles"])


def _update(db, user, model, role, data):
    if role not in roles_for(db, user.id):
        raise HTTPException(403, "This account cannot update that profile")
    profile = db.scalar(select(model).where(model.user_id == user.id))
    if profile is None:
        raise HTTPException(404, "Profile not found")
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "At least one profile field is required")
    if "full_name" in changes:
        changes["full_name"] = changes["full_name"].strip()
        if not changes["full_name"]:
            raise HTTPException(422, "Name cannot be blank")
    for key, value in changes.items():
        setattr(profile, key, value)
    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return profile


@router.put("/parent/me", response_model=ParentRead)
def update_parent(data: ProfileUpdate, user: CurrentUser, db: Db):
    return _update(db, user, StudentParent, "parent", data)


@router.put("/teacher/me", response_model=TeacherRead)
def update_teacher(data: ProfileUpdate, user: CurrentUser, db: Db):
    return _update(db, user, Teacher, "teacher", data)


@router.put("/authority/me", response_model=AuthorityRead)
def update_authority(data: ProfileUpdate, user: CurrentUser, db: Db):
    return _update(db, user, Authority, "authority", data)


@router.get("/parents", response_model=list[ParentRead])
def list_parents(user: AuthorityUser, db: Db):
    return db.scalars(select(StudentParent).order_by(StudentParent.full_name, StudentParent.id)).all()
