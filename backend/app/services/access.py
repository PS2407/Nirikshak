"""Who can see and manage which batches, offerings and users."""

from sqlalchemy import Select, and_, false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import Principal
from app.models import (
    Batch,
    Enrollment,
    EnrollmentStatus,
    FacultyAssignment,
    ModuleOffering,
    Role,
    RoleAssignment,
)


def batch_visibility_filter(principal: Principal):  # noqa: ANN201
    """SQL condition selecting the batches this principal may see."""
    if principal.is_owner:
        return None
    conditions = []
    if principal.director_centres:
        conditions.append(Batch.centre_id.in_(principal.director_centres))
    for centre_id, course_id in principal.lead_scopes:
        conditions.append(and_(Batch.centre_id == centre_id, Batch.course_id == course_id))
    if principal.faculty_centres:
        taught = (
            select(ModuleOffering.batch_id)
            .join(FacultyAssignment, FacultyAssignment.offering_id == ModuleOffering.id)
            .where(FacultyAssignment.user_id == principal.user.id)
        )
        conditions.append(Batch.id.in_(taught))
    if principal.student_centres:
        enrolled = select(Enrollment.batch_id).where(
            Enrollment.user_id == principal.user.id, Enrollment.status == EnrollmentStatus.ACTIVE
        )
        conditions.append(Batch.id.in_(enrolled))
    return or_(*conditions) if conditions else false()


def visible_batches(principal: Principal) -> Select:
    query = select(Batch)
    condition = batch_visibility_filter(principal)
    return query if condition is None else query.where(condition)


async def can_view_batch(db: AsyncSession, principal: Principal, batch: Batch) -> bool:
    if principal.is_owner or principal.directs(batch.centre_id) or principal.leads(batch.centre_id, batch.course_id):
        return True
    query = visible_batches(principal).where(Batch.id == batch.id)
    return (await db.scalar(query)) is not None


def can_manage_batch(principal: Principal, batch: Batch) -> bool:
    """Create or change a batch, its module dates, faculty and students."""
    return principal.is_owner or principal.leads(batch.centre_id, batch.course_id)


def can_create_batch(principal: Principal, centre_id: int, course_id: int) -> bool:
    return principal.is_owner or principal.leads(centre_id, course_id)


async def faculty_ids_in_centres(db: AsyncSession, centre_ids: set[int]) -> set[int]:
    if not centre_ids:
        return set()
    rows = await db.scalars(
        select(RoleAssignment.user_id).where(
            RoleAssignment.role == Role.FACULTY, RoleAssignment.centre_id.in_(centre_ids)
        )
    )
    return set(rows)
