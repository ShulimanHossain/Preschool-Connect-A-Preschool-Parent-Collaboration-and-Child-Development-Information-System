"""Pydantic schemas for rewards, badges, growth garden, and home-learning missions."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class StarCategoryRead(BaseModel):
    code: str
    label: str
    icon: str
    teacher_awardable: bool


class StarAwardItem(BaseModel):
    enrollment_id: int = Field(gt=0)
    category: str = Field(min_length=1, max_length=30)
    points: int = Field(default=1, ge=1, le=3)
    note: str | None = Field(default=None, max_length=255)


class StarAwardBulkInput(BaseModel):
    section_id: int = Field(gt=0)
    awards: list[StarAwardItem] = Field(min_length=1)


class StarVoidInput(BaseModel):
    reason: str = Field(min_length=1, max_length=255)


class StarEventRead(ORM):
    id: int
    enrollment_id: int
    academic_year_id: int
    section_id: int
    category: str
    points: int
    note: str | None
    awarded_on: date
    source: str
    mission_submission_id: int | None
    awarded_by_user_id: int
    voided_at: datetime | None
    voided_by_user_id: int | None
    void_reason: str | None
    created_at: datetime


class BadgeDefinitionRead(ORM):
    id: int
    code: str
    name: str
    description: str
    icon: str
    rule_type: str
    threshold: int
    category: str | None
    sort_order: int
    is_active: bool


class GardenThemeInput(BaseModel):
    theme: Literal["flower", "tree", "rocket"]
