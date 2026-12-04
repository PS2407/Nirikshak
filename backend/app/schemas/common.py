from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

from app.models import BatchMode, Role

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)]
PRN = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth ----------
class LoginRequest(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)] = Field(
        description="Email address or PRN"
    )
    password: str = Field(min_length=1, max_length=200)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=1, max_length=200)


class RoleOut(BaseModel):
    id: int
    role: Role
    centre_id: int | None = None
    centre_name: str | None = None
    course_id: int | None = None
    course_code: str | None = None


class MeOut(BaseModel):
    id: int
    email: str
    full_name: str
    prn: str | None
    must_change_password: bool
    primary_role: Role | None
    roles: list[RoleOut]


# ---------- organisation ----------
class CentreIn(BaseModel):
    code: Code
    name: Name
    city: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None


class CentreUpdate(BaseModel):
    name: Name | None = None
    city: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    is_active: bool | None = None


class CentreOut(ORM):
    id: int
    code: str
    name: str
    city: str | None
    is_active: bool


class ModuleIn(BaseModel):
    code: Code
    name: Name
    description: str | None = Field(default=None, max_length=5000)
    sequence: int = Field(default=1, ge=1, le=100)
    hours: int | None = Field(default=None, ge=0, le=2000)


class ModuleUpdate(BaseModel):
    name: Name | None = None
    description: str | None = Field(default=None, max_length=5000)
    sequence: int | None = Field(default=None, ge=1, le=100)
    hours: int | None = Field(default=None, ge=0, le=2000)
    is_active: bool | None = None


class ModuleOut(ORM):
    id: int
    course_id: int
    code: str
    name: str
    description: str | None
    sequence: int
    hours: int | None
    is_active: bool


class CourseIn(BaseModel):
    code: Code
    name: Name
    description: str | None = Field(default=None, max_length=5000)


class CourseUpdate(BaseModel):
    name: Name | None = None
    description: str | None = Field(default=None, max_length=5000)
    is_active: bool | None = None


class CourseOut(ORM):
    id: int
    code: str
    name: str
    description: str | None
    is_active: bool
    module_count: int = 0


class CourseDetail(CourseOut):
    modules: list[ModuleOut] = []


class UserBrief(ORM):
    id: int
    full_name: str
    email: str


class BatchIn(BaseModel):
    centre_id: int
    course_id: int
    name: Name
    mode: BatchMode
    start_date: date
    end_date: date | None = None

    @model_validator(mode="after")
    def _dates(self):  # noqa: ANN202
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date")
        return self


class BatchUpdate(BaseModel):
    name: Name | None = None
    mode: BatchMode | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None


class BatchOut(BaseModel):
    id: int
    centre_id: int
    centre_name: str
    course_id: int
    course_code: str
    course_name: str
    name: str
    mode: BatchMode
    start_date: date
    end_date: date | None
    is_active: bool
    student_count: int = 0
    can_manage: bool = False


class OfferingOut(BaseModel):
    id: int
    module_id: int
    module_code: str
    module_name: str
    sequence: int
    start_date: date | None
    end_date: date | None
    faculty: list[UserBrief]


class BatchDetail(BatchOut):
    offerings: list[OfferingOut]


class OfferingUpdate(BaseModel):
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def _dates(self):  # noqa: ANN202
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date")
        return self


class FacultySet(BaseModel):
    user_ids: list[int] = Field(max_length=20)


# ---------- users ----------
class RoleGrant(BaseModel):
    role: Role
    centre_id: int | None = None
    course_id: int | None = None


class StaffCreate(BaseModel):
    email: EmailStr
    full_name: Name
    phone: Phone | None = None
    role: Role
    centre_id: int | None = None
    course_id: int | None = None


class StudentCreate(BaseModel):
    prn: PRN
    full_name: Name
    email: EmailStr
    phone: Phone | None = None


class UserUpdate(BaseModel):
    full_name: Name | None = None
    phone: Phone | None = None
    is_active: bool | None = None


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    prn: str | None
    phone: str | None
    is_active: bool
    must_change_password: bool
    last_login_at: datetime | None
    roles: list[RoleOut]


class CreatedAccount(BaseModel):
    user: UserOut
    temporary_password: str | None = Field(
        default=None, description="Shown once; give it to the user. None when an existing account was reused."
    )


class StudentRow(BaseModel):
    user_id: int
    prn: str | None
    full_name: str
    email: str
    phone: str | None
    is_active: bool
    enrollment_status: str
    last_login_at: datetime | None


class BulkRowError(BaseModel):
    row: int
    message: str


class BulkCredential(BaseModel):
    prn: str
    full_name: str
    email: str
    temporary_password: str


class BulkUploadResult(BaseModel):
    dry_run: bool
    total_rows: int
    created: int
    enrolled_existing: int
    already_enrolled: int
    errors: list[BulkRowError]
    credentials: list[BulkCredential]
    columns: dict[str, str] = Field(
        default_factory=dict, description="Which column of the sheet was used for each field"
    )
