from datetime import date, datetime
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Login(BaseModel):
    identifier: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=200)

    @field_validator("identifier")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Email or user ID is required")
        return value.lower() if "@" in value else value.upper()


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str
    must_change_password: bool


class PasswordUpdate(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=1, max_length=200)


class UserRead(ORM):
    id: int
    user_code: str
    email: str
    role: str
    is_active: bool
    must_change_password: bool
    created_at: datetime


class ProfileRead(ORM):
    id: int
    user_id: int
    full_name: str
    phone: str | None


class ParentRead(ProfileRead):
    pass


class TeacherRead(ProfileRead):
    hire_date: date | None


class AuthorityRead(ProfileRead):
    designation: str


class Me(BaseModel):
    user: UserRead
    profile: ParentRead | TeacherRead | AuthorityRead | None


class AccountCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    hire_date: date | None = None
    designation: str | None = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("A valid email address is required")
        return value


class AdminAccountCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    phone: str = Field(min_length=1, max_length=30)
    designation: str = Field(min_length=1, max_length=100)

    @field_validator("full_name", "phone", "designation")
    @classmethod
    def require_non_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field is required")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("A valid email address is required")
        return value


class AccountUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None
    hire_date: date | None = None
    designation: str | None = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("A valid email address is required")
        return value


class AccountCreated(BaseModel):
    user: UserRead
    profile: ProfileRead
    temporary_password: str


class StudentInput(BaseModel):
    user_id: int | None = Field(default=None, gt=0)
    parent_id: int = Field(gt=0)
    full_name: str = Field(min_length=1, max_length=150)
    date_of_birth: date | None = None
    admission_date: date
    is_active: bool = True


class StudentRead(ORM):
    id: int
    user_id: int | None = None
    student_user_code: str | None = None
    parent_id: int
    parent_name: str | None = None
    parent_email: str | None = None
    parent_phone: str | None = None
    full_name: str
    date_of_birth: date | None
    admission_date: date
    is_active: bool


class AcademicYearInput(BaseModel):
    year_name: str = Field(min_length=1, max_length=20)
    start_date: date
    end_date: date
    status: Literal["upcoming", "active", "completed"] = "upcoming"

    @model_validator(mode="after")
    def dates_ordered(self):
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        return self


class AcademicYearRead(ORM):
    id: int
    year_name: str
    start_date: date
    end_date: date
    status: str


class ClassInput(BaseModel):
    academic_year_id: int = Field(gt=0)
    class_name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    is_active: bool = True


class ClassRead(ORM):
    id: int
    academic_year_id: int
    class_name: str
    description: str | None
    is_active: bool


class SectionInput(BaseModel):
    academic_year_id: int = Field(gt=0)
    class_id: int = Field(gt=0)
    section_name: str = Field(min_length=1, max_length=50)
    capacity: int = Field(default=15, ge=1)
    teacher_id: int | None = Field(default=None, gt=0)


class SectionRead(ORM):
    id: int
    academic_year_id: int
    class_id: int
    section_name: str
    capacity: int


class EnrollmentInput(BaseModel):
    student_id: int = Field(gt=0)
    academic_year_id: int = Field(gt=0)
    section_id: int = Field(gt=0)
    enrollment_date: date
    status: Literal["active", "completed", "withdrawn"] = "active"


class EnrollmentStudentInput(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    date_of_birth: date | None = None
    admission_date: date


class EnrollmentParentInput(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("A valid email address is required")
        return value


class CompleteEnrollmentInput(BaseModel):
    student_id: int | None = Field(default=None, gt=0)
    student: EnrollmentStudentInput | None = None
    parent_id: int | None = Field(default=None, gt=0)
    parent: EnrollmentParentInput | None = None
    academic_year_id: int = Field(gt=0)
    section_id: int = Field(gt=0)
    enrollment_date: date
    status: Literal["active", "completed", "withdrawn"] = "active"


class PublicEnrollmentInput(BaseModel):
    student_id: int | None = Field(default=None, gt=0)
    student: EnrollmentStudentInput | None = None
    parent_id: int | None = Field(default=None, gt=0)
    parent: EnrollmentParentInput | None = None
    academic_year_id: int = Field(gt=0)
    class_id: int = Field(gt=0)
    enrollment_date: date


class EnrollmentRead(ORM):
    id: int
    student_id: int
    academic_year_id: int
    section_id: int
    enrollment_date: date
    status: str


class SectionMove(BaseModel):
    section_id: int = Field(gt=0)
    change_reason: str | None = None


class EnrollmentHistoryRead(ORM):
    id: int
    enrollment_id: int
    academic_year_id: int
    from_section_id: int | None
    to_section_id: int
    changed_at: datetime
    changed_by_user_id: int | None
    change_reason: str | None


class AssignmentInput(BaseModel):
    teacher_id: int = Field(gt=0)
    change_reason: str | None = None


class AssignmentRead(ORM):
    id: int
    teacher_id: int
    section_id: int
    assigned_at: datetime
    ended_at: datetime | None
    assigned_by_user_id: int | None
    ended_by_user_id: int | None
    change_reason: str | None


class AttendanceEntry(BaseModel):
    enrollment_id: int = Field(gt=0)
    status: Literal["present", "absent", "late"]
    remarks: str | None = None


class AttendanceSubmit(BaseModel):
    attendance_date: date
    records: list[AttendanceEntry] = Field(min_length=1)


class AttendanceRead(ORM):
    id: int
    enrollment_id: int
    academic_year_id: int
    section_id: int
    attendance_date: date
    status: str
    remarks: str | None
    recorded_by_user_id: int
    last_modified_by_user_id: int | None
    created_at: datetime
    updated_at: datetime


class AttendanceAuditRead(ORM):
    id: int
    attendance_id: int
    action_type: str
    old_status: str | None
    new_status: str
    old_remarks: str | None
    new_remarks: str | None
    changed_by_user_id: int
    changed_at: datetime
