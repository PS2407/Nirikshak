"""Staff accounts, roles, and account management."""

from fastapi import APIRouter, status
from sqlalchemy import and_, false, func, or_, select
from sqlalchemy.orm import selectinload

from app.core.deps import DB, CurrentPrincipal, OwnerPrincipal, forbidden, not_found
from app.core.principal import Principal
from app.core.security import TEMP_PASSWORD_ROUNDS, generate_temporary_password, hash_password
from app.models import (
    Batch,
    Enrollment,
    FacultyAssignment,
    ModuleOffering,
    Role,
    RoleAssignment,
    User,
)
from app.schemas.common import CreatedAccount, RoleGrant, StaffCreate, UserOut, UserUpdate
from app.services.accounts import (
    add_role,
    bad_request,
    ensure_email_free,
    lookup_names,
    new_user,
    normalise_email,
    user_out,
)
from app.services.audit import audit

router = APIRouter(prefix="/users", tags=["users"])


def _visible_user_condition(principal: Principal):  # noqa: ANN202
    """Users this principal may list: owner all; others only inside their scope."""
    if principal.is_owner:
        return None
    conditions = []
    if principal.director_centres:
        conditions.append(
            User.id.in_(select(RoleAssignment.user_id).where(RoleAssignment.centre_id.in_(principal.director_centres)))
        )
    for centre_id, course_id in principal.lead_scopes:
        conditions.append(
            User.id.in_(
                select(Enrollment.user_id)
                .join(Batch, Batch.id == Enrollment.batch_id)
                .where(Batch.centre_id == centre_id, Batch.course_id == course_id)
            )
        )
        conditions.append(
            User.id.in_(
                select(RoleAssignment.user_id).where(
                    RoleAssignment.role == Role.FACULTY, RoleAssignment.centre_id == centre_id
                )
            )
        )
    if principal.faculty_centres:
        taught_batches = (
            select(ModuleOffering.batch_id)
            .join(FacultyAssignment, FacultyAssignment.offering_id == ModuleOffering.id)
            .where(FacultyAssignment.user_id == principal.user.id)
        )
        conditions.append(User.id.in_(select(Enrollment.user_id).where(Enrollment.batch_id.in_(taught_batches))))
    return or_(*conditions) if conditions else false()


async def _lead_manages_student(db: DB, principal: Principal, user_id: int) -> bool:
    if not principal.lead_scopes:
        return False
    scope = or_(*[and_(Batch.centre_id == c, Batch.course_id == k) for c, k in principal.lead_scopes])
    found = await db.scalar(
        select(Enrollment.id)
        .join(Batch, Batch.id == Enrollment.batch_id)
        .where(Enrollment.user_id == user_id, scope)
        .limit(1)
    )
    return found is not None


async def _load_user(db: DB, user_id: int) -> User:
    user = await db.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))
    if user is None:
        raise not_found("User")
    return user


async def _can_manage_account(db: DB, principal: Principal, user: User) -> bool:
    if principal.is_owner:
        return True
    is_only_student = all(r.role == Role.STUDENT for r in user.roles)
    return is_only_student and await _lead_manages_student(db, principal, user.id)


@router.get("", response_model=list[UserOut])
async def list_users(
    db: DB,
    principal: CurrentPrincipal,
    role: Role | None = None,
    centre_id: int | None = None,
    q: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[UserOut]:
    if not principal.is_staff:
        raise forbidden()
    query = select(User).options(selectinload(User.roles))
    condition = _visible_user_condition(principal)
    if condition is not None:
        query = query.where(condition)
    if role is not None or centre_id is not None:
        sub = select(RoleAssignment.user_id)
        if role is not None:
            sub = sub.where(RoleAssignment.role == role)
        if centre_id is not None:
            sub = sub.where(RoleAssignment.centre_id == centre_id)
        query = query.where(User.id.in_(sub))
    if q:
        like = f"%{q.strip().lower()}%"
        query = query.where(
            or_(func.lower(User.full_name).like(like), func.lower(User.email).like(like), User.prn.ilike(like))
        )
    query = query.order_by(User.full_name).limit(min(max(limit, 1), 500)).offset(max(offset, 0))
    users = list(await db.scalars(query))
    centres, courses = await lookup_names(db)
    return [user_out(u, centres, courses) for u in users]


@router.post("", response_model=CreatedAccount, status_code=status.HTTP_201_CREATED)
async def create_staff(body: StaffCreate, db: DB, principal: OwnerPrincipal) -> CreatedAccount:
    if body.role == Role.STUDENT:
        raise bad_request("Add students from their batch page")
    email = normalise_email(str(body.email))
    await ensure_email_free(db, email)
    user, temp = new_user(email, body.full_name, body.phone)
    db.add(user)
    await add_role(db, user, RoleGrant(role=body.role, centre_id=body.centre_id, course_id=body.course_id))
    await db.flush()
    audit(db, principal, "staff_created", "user", user.id, role=body.role.value, centre_id=body.centre_id)
    await db.commit()
    centres, courses = await lookup_names(db)
    return CreatedAccount(user=user_out(user, centres, courses), temporary_password=temp)


@router.get("/{user_id}", response_model=UserOut)
async def get_user(user_id: int, db: DB, principal: CurrentPrincipal) -> UserOut:
    query = select(User).options(selectinload(User.roles)).where(User.id == user_id)
    if user_id != principal.user.id:
        if not principal.is_staff:
            raise forbidden()
        condition = _visible_user_condition(principal)
        if condition is not None:
            query = query.where(condition)
    user = await db.scalar(query)
    if user is None:
        raise not_found("User")
    centres, courses = await lookup_names(db)
    return user_out(user, centres, courses)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(user_id: int, body: UserUpdate, db: DB, principal: CurrentPrincipal) -> UserOut:
    user = await _load_user(db, user_id)
    if not await _can_manage_account(db, principal, user):
        raise forbidden()
    changes = body.model_dump(exclude_unset=True)
    if changes.get("is_active") is False and user.id == principal.user.id:
        raise bad_request("You cannot deactivate your own account")
    for field, value in changes.items():
        setattr(user, field, value)
    if changes.get("is_active") is False:
        user.token_version += 1  # end their current logins
    audit(db, principal, "user_updated", "user", user.id, **changes)
    await db.commit()
    centres, courses = await lookup_names(db)
    return user_out(user, centres, courses)


@router.post("/{user_id}/reset-password", response_model=CreatedAccount)
async def reset_password(user_id: int, db: DB, principal: CurrentPrincipal) -> CreatedAccount:
    user = await _load_user(db, user_id)
    if not await _can_manage_account(db, principal, user):
        raise forbidden()
    temp = generate_temporary_password()
    user.password_hash = hash_password(temp, TEMP_PASSWORD_ROUNDS)
    user.must_change_password = True
    user.token_version += 1
    user.failed_login_count = 0
    user.locked_until = None
    audit(db, principal, "password_reset", "user", user.id)
    await db.commit()
    centres, courses = await lookup_names(db)
    return CreatedAccount(user=user_out(user, centres, courses), temporary_password=temp)


@router.post("/{user_id}/roles", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def grant_role(user_id: int, body: RoleGrant, db: DB, principal: OwnerPrincipal) -> UserOut:
    user = await _load_user(db, user_id)
    if body.role == Role.STUDENT:
        raise bad_request("Students get their role when enrolled in a batch")
    await add_role(db, user, body)
    audit(db, principal, "role_granted", "user", user.id, **body.model_dump(mode="json"))
    await db.commit()
    centres, courses = await lookup_names(db)
    return user_out(user, centres, courses)


@router.delete("/{user_id}/roles/{role_id}", response_model=UserOut)
async def revoke_role(user_id: int, role_id: int, db: DB, principal: OwnerPrincipal) -> UserOut:
    user = await _load_user(db, user_id)
    assignment = next((r for r in user.roles if r.id == role_id), None)
    if assignment is None:
        raise not_found("Role")
    if assignment.role == Role.OWNER:
        owners = await db.scalar(select(func.count()).where(RoleAssignment.role == Role.OWNER))
        if owners <= 1:
            raise bad_request("The platform must keep at least one owner")
    if assignment.role == Role.FACULTY:
        # Remove them from modules they were teaching at that centre.
        offerings = (
            select(ModuleOffering.id)
            .join(Batch, Batch.id == ModuleOffering.batch_id)
            .where(Batch.centre_id == assignment.centre_id)
        )
        for fa in await db.scalars(
            select(FacultyAssignment).where(
                FacultyAssignment.user_id == user.id, FacultyAssignment.offering_id.in_(offerings)
            )
        ):
            await db.delete(fa)
    user.roles.remove(assignment)
    await db.delete(assignment)
    audit(db, principal, "role_revoked", "user", user.id, role=assignment.role.value, centre_id=assignment.centre_id)
    await db.commit()
    centres, courses = await lookup_names(db)
    return user_out(user, centres, courses)
