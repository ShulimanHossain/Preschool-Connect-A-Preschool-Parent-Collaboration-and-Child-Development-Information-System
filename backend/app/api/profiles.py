from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.dependencies import CurrentUser, Db
from backend.app.service.accounts import profile_for

router = APIRouter(prefix="/profiles", tags=["profiles"])


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)


@router.put("/me")
def update_my_profile(data: ProfileUpdate, user: CurrentUser, db: Db):
    profile = profile_for(db, user)
    if profile is None:
        raise HTTPException(404, "Profile not found")
    profile.full_name = data.full_name.strip()
    if not profile.full_name:
        raise HTTPException(422, "Name cannot be blank")
    profile.phone = data.phone
    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return profile
