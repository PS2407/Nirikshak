"""Creating accounts, granting roles, and presenting users."""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TEMP_PASSWORD_ROUNDS, generate_temporary_password, hash_password
from app.models import Centre, Course, Role, RoleAssignment, User
from app.schemas.common import RoleGrant, RoleOut, UserOut


def bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def normalise_email(email: str) -> str:
    return email.strip().lower()


async def validate_grant(db: AsyncSession, grant: RoleGrant) -> None:
    """Check the scope fields match the role and point at real rows."""
    role = grant.role
    if role == Role.OWNER:
        if grant.centre_id or grant.course_id:
            raise bad_request("The owner role has no centre or course")
        return
    if grant.centre_id is None:
        raise bad_request("A centre is required for this role")
    centre = await db.get(Centre, grant.centre_id)
    if centre is None:
        raise bad_request("Centre not found")
    if role == Role.MODULE_LEAD:
        if grant.course_id is None:
            raise bad_request("A module lead needs a course")
        if await db.get(Course, grant.course_id) is None:
            raise bad_request("Course not found")
        existing = await db.scalar(
            select(RoleAssignment).where(
                RoleAssignment.role == Role.MODULE_LEAD,
                RoleAssignment.centre_id == grant.centre_id,
                RoleAssignment.course_id == grant.course_id,
            )
        )
        if existing is not None:
            raise conflict("This course already has a module lead at this centre. Remove that role first.")
    elif grant.course_id is not None:
        raise bad_request("Only a module lead is scoped to a course")


async def add_role(db: AsyncSession, user: User, grant: RoleGrant) -> RoleAssignment:
    await validate_grant(db, grant)
    for existing in user.roles:
        if (existing.role, existing.centre_id, existing.course_id) == (
            grant.role,
            grant.centre_id,
            grant.course_id,
        ):
            raise conflict("The user already has this role")
    assignment = RoleAssignment(role=grant.role, centre_id=grant.centre_id, course_id=grant.course_id)
    user.roles.append(assignment)
    return assignment


async def ensure_email_free(db: AsyncSession, email: str) -> None:
    if await db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise conflict("An account with this email already exists")


async def ensure_prn_free(db: AsyncSession, prn: str) -> None:
    if await db.scalar(select(User.id).where(User.prn == prn)) is not None:
        raise conflict("An account with this PRN already exists")


def new_user(
    email: str,
    full_name: str,
    phone: str | None = None,
    prn: str | None = None,
    password_hash: str | None = None,
    password: str | None = None,
) -> tuple[User, str]:
    """A new account with a temporary password the user must change at first login."""
    password = password or generate_temporary_password()
    user = User(
        email=normalise_email(email),
        full_name=full_name.strip(),
        phone=(phone or None),
        prn=prn,
        password_hash=password_hash or hash_password(password, TEMP_PASSWORD_ROUNDS),
        must_change_password=True,
    )
    user.roles = []
    return user, password


async def lookup_names(db: AsyncSession) -> tuple[dict[int, str], dict[int, str]]:
    centres = {c.id: c.name for c in await db.scalars(select(Centre))}
    courses = {c.id: c.code for c in await db.scalars(select(Course))}
    return centres, courses


def role_out(ra: RoleAssignment, centres: dict[int, str], courses: dict[int, str]) -> RoleOut:
    return RoleOut(
        id=ra.id,
        role=ra.role,
        centre_id=ra.centre_id,
        centre_name=centres.get(ra.centre_id) if ra.centre_id else None,
        course_id=ra.course_id,
        course_code=courses.get(ra.course_id) if ra.course_id else None,
    )


def user_out(user: User, centres: dict[int, str], courses: dict[int, str]) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        prn=user.prn,
        phone=user.phone,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        last_login_at=user.last_login_at,
        roles=[role_out(ra, centres, courses) for ra in user.roles],
    )
