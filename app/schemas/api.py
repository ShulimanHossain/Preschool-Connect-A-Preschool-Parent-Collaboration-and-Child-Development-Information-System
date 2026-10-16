import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ParentRegistration(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=12, max_length=200)
    full_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("email")
    @classmethod
    def valid_email(cls, v):
        v = v.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", v):
            raise ValueError("Valid email required")
        return v

    @field_validator("full_name")
    @classmethod
    def trim_name(cls, v):
        if not v.strip():
            raise ValueError("Name cannot be blank")
        return v.strip()


class TeacherCreate(ParentRegistration):
    hire_date: date | None = None


class Login(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=1, max_length=200)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    roles: list[str]


class UserPublic(ORM):
    id: int
    email: str
    is_active: bool
    created_at: datetime


class ParentRead(ORM):
    id: int
    user_id: int
    full_name: str
    phone: str | None
    created_at: datetime
    updated_at: datetime


class TeacherRead(ORM):
    id: int
    user_id: int
    full_name: str
    phone: str | None
    hire_date: date | None
    created_at: datetime
    updated_at: datetime


class AuthorityRead(ORM):
    id: int
    user_id: int
    full_name: str
    phone: str | None
    designation: str
    created_at: datetime
    updated_at: datetime


class Me(BaseModel):
    user: UserPublic
    roles: list[str]
    parent: ParentRead | None = None
    teacher: TeacherRead | None = None
    authority: AuthorityRead | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)


class PasswordUpdate(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=12, max_length=200)


class StudentInput(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    date_of_birth: date | None = None
    admission_date: date
    is_active: bool = True

    @field_validator("full_name")
    @classmethod
    def trim_name(cls, v):
        if not v.strip():
            raise ValueError("Name cannot be blank")
        return v.strip()


class StudentRead(ORM):
    id: int
    full_name: str
    date_of_birth: date | None
    admission_date: date
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RelationshipInput(BaseModel):
    student_id: int = Field(gt=0)
    parent_id: int = Field(gt=0)
    relationship_to_child: str | None = Field(default=None, max_length=50)


class RelationshipRead(ORM):
    id: int
    student_id: int
    parent_id: int
    relationship_to_child: str | None
    created_at: datetime


class RelationshipUpdate(BaseModel):
    relationship_to_child: str | None = Field(default=None, max_length=50)


class SessionInput(BaseModel):
    session_name: str = Field(min_length=1, max_length=50)
    start_date: date
    end_date: date
    is_active: bool = False

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class SessionRead(ORM):
    id: int
    session_name: str
    start_date: date
    end_date: date
    is_active: bool
    created_at: datetime


class EnrollmentInput(BaseModel):
    student_id: int = Field(gt=0)
    academic_session_id: int = Field(gt=0)
    enrollment_date: date
    end_date: date | None = None
    status: Literal["active", "completed", "withdrawn"] = "active"

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date and self.end_date < self.enrollment_date:
            raise ValueError("end_date must be on or after enrollment_date")
        return self


class EnrollmentRead(ORM):
    id: int
    student_id: int
    academic_session_id: int
    enrollment_date: date
    end_date: date | None
    status: str
    created_at: datetime
    updated_at: datetime
