"""A role-aware summary for the home page."""

from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.core.deps import DB, CurrentPrincipal
from app.models import (
    Batch,
    Centre,
    Course,
    Enrollment,
    EnrollmentStatus,
    FacultyAssignment,
    ModuleOffering,
    Role,
    RoleAssignment,
)
from app.models.enums import BatchMode
from app.services.access import batch_visibility_filter

router = APIRouter(tags=["dashboard"])


class Stat(BaseModel):
    label: str
    value: int


class TeachingItem(BaseModel):
    offering_id: int
    batch_id: int
    batch_name: str
    course_code: str
    mode: BatchMode
    module_code: str
    module_name: str
    start_date: date | None
    end_date: date | None
    student_count: int


class StudentModule(BaseModel):
    module_code: str
    module_name: str
    start_date: date | None
    end_date: date | None
    faculty: list[str]


class StudentBatch(BaseModel):
    batch_id: int
    batch_name: str
    course_code: str
    course_name: str
    mode: BatchMode
    modules: list[StudentModule]


class Dashboard(BaseModel):
    primary_role: Role | None
    stats: list[Stat]
    alerts: list[str]
    teaching: list[TeachingItem]
    my_batches: list[StudentBatch]


@router.get("/dashboard", response_model=Dashboard)
async def dashboard(db: DB, principal: CurrentPrincipal) -> Dashboard:
    stats: list[Stat] = []
    alerts: list[str] = []
    batch_filter = batch_visibility_filter(principal)

    def scoped(query):  # noqa: ANN001, ANN202
        return query if batch_filter is None else query.where(batch_filter)

    if principal.is_staff and (principal.is_owner or principal.director_centres or principal.lead_scopes):
        if principal.is_owner:
            stats.append(Stat(label="Centres", value=await db.scalar(select(func.count(Centre.id))) or 0))
            stats.append(Stat(label="Courses", value=await db.scalar(select(func.count(Course.id))) or 0))

        active_batch_ids = select(Batch.id).where(Batch.is_active.is_(True))
        active_batch_ids = scoped(active_batch_ids)
        stats.append(
            Stat(
                label="Active batches",
                value=await db.scalar(select(func.count()).select_from(active_batch_ids.subquery())) or 0,
            )
        )
        stats.append(
            Stat(
                label="Students",
                value=await db.scalar(
                    select(func.count(func.distinct(Enrollment.user_id))).where(
                        Enrollment.batch_id.in_(active_batch_ids), Enrollment.status == EnrollmentStatus.ACTIVE
                    )
                )
                or 0,
            )
        )
        faculty_query = select(func.count(func.distinct(RoleAssignment.user_id))).where(
            RoleAssignment.role == Role.FACULTY
        )
        if not principal.is_owner:
            centres = principal.director_centres | {c for c, _ in principal.lead_scopes}
            faculty_query = faculty_query.where(RoleAssignment.centre_id.in_(centres))
        stats.append(Stat(label="Faculty", value=await db.scalar(faculty_query) or 0))

        # Modules in active batches with nobody assigned to teach them.
        unassigned = await db.execute(
            scoped(
                select(Batch.name, Course.code, func.count(ModuleOffering.id))
                .join(Course, Course.id == Batch.course_id)
                .join(ModuleOffering, ModuleOffering.batch_id == Batch.id)
                .where(
                    Batch.is_active.is_(True),
                    ~select(FacultyAssignment.id).where(FacultyAssignment.offering_id == ModuleOffering.id).exists(),
                )
                .group_by(Batch.id, Batch.name, Course.code)
            )
        )
        for batch_name, course_code, count in unassigned.all():
            alerts.append(f"{course_code} {batch_name}: {count} module{'s' if count != 1 else ''} without faculty")

    teaching: list[TeachingItem] = []
    if principal.faculty_centres:
        offerings = list(
            await db.scalars(
                select(ModuleOffering)
                .join(FacultyAssignment, FacultyAssignment.offering_id == ModuleOffering.id)
                .join(Batch, Batch.id == ModuleOffering.batch_id)
                .options(
                    selectinload(ModuleOffering.module),
                    selectinload(ModuleOffering.batch).selectinload(Batch.course),
                )
                .where(FacultyAssignment.user_id == principal.user.id, Batch.is_active.is_(True))
            )
        )
        batch_ids = list({o.batch_id for o in offerings})
        counts = (
            dict(
                (
                    await db.execute(
                        select(Enrollment.batch_id, func.count())
                        .where(Enrollment.batch_id.in_(batch_ids), Enrollment.status == EnrollmentStatus.ACTIVE)
                        .group_by(Enrollment.batch_id)
                    )
                ).all()
            )
            if batch_ids
            else {}
        )
        for o in sorted(offerings, key=lambda o: (o.start_date or date.max, o.module.code)):
            teaching.append(
                TeachingItem(
                    offering_id=o.id,
                    batch_id=o.batch_id,
                    batch_name=o.batch.name,
                    course_code=o.batch.course.code,
                    mode=o.batch.mode,
                    module_code=o.module.code,
                    module_name=o.module.name,
                    start_date=o.start_date,
                    end_date=o.end_date,
                    student_count=counts.get(o.batch_id, 0),
                )
            )
        stats.append(Stat(label="Modules I teach", value=len(teaching)))

    my_batches: list[StudentBatch] = []
    if principal.student_centres:
        batches = list(
            await db.scalars(
                select(Batch)
                .join(Enrollment, Enrollment.batch_id == Batch.id)
                .options(
                    selectinload(Batch.course),
                    selectinload(Batch.offerings).selectinload(ModuleOffering.module),
                    selectinload(Batch.offerings)
                    .selectinload(ModuleOffering.faculty)
                    .selectinload(FacultyAssignment.user),
                )
                .where(Enrollment.user_id == principal.user.id, Enrollment.status == EnrollmentStatus.ACTIVE)
            )
        )
        for b in batches:
            offerings = sorted(b.offerings, key=lambda o: (o.module.sequence, o.module.code))
            my_batches.append(
                StudentBatch(
                    batch_id=b.id,
                    batch_name=b.name,
                    course_code=b.course.code,
                    course_name=b.course.name,
                    mode=b.mode,
                    modules=[
                        StudentModule(
                            module_code=o.module.code,
                            module_name=o.module.name,
                            start_date=o.start_date,
                            end_date=o.end_date,
                            faculty=[fa.user.full_name for fa in o.faculty],
                        )
                        for o in offerings
                    ],
                )
            )
        if not principal.is_staff:
            stats.append(Stat(label="Modules", value=sum(len(b.modules) for b in my_batches)))

    return Dashboard(
        primary_role=principal.primary_role,
        stats=stats,
        alerts=alerts,
        teaching=teaching,
        my_batches=my_batches,
    )
