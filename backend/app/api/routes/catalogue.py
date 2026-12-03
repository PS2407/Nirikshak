"""Centres and the central course catalogue (courses and their modules)."""

from fastapi import APIRouter, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.deps import DB, CurrentPrincipal, OwnerPrincipal, not_found
from app.models import Batch, Centre, Course, Module, ModuleOffering
from app.schemas.common import (
    CentreIn,
    CentreOut,
    CentreUpdate,
    CourseDetail,
    CourseIn,
    CourseOut,
    CourseUpdate,
    ModuleIn,
    ModuleOut,
    ModuleUpdate,
)
from app.services.accounts import conflict
from app.services.audit import audit

router = APIRouter(tags=["catalogue"])


# ---------- centres ----------
@router.get("/centres", response_model=list[CentreOut])
async def list_centres(db: DB, principal: CurrentPrincipal) -> list[Centre]:
    query = select(Centre).order_by(Centre.name)
    if not principal.is_owner:
        ids = (
            principal.director_centres
            | {c for c, _ in principal.lead_scopes}
            | principal.faculty_centres
            | principal.student_centres
        )
        query = query.where(Centre.id.in_(ids))
    return list(await db.scalars(query))


@router.post("/centres", response_model=CentreOut, status_code=status.HTTP_201_CREATED)
async def create_centre(body: CentreIn, db: DB, principal: OwnerPrincipal) -> Centre:
    centre = Centre(code=body.code.upper(), name=body.name, city=body.city)
    db.add(centre)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise conflict("A centre with this code already exists") from None
    audit(db, principal, "centre_created", "centre", centre.id, code=centre.code)
    await db.commit()
    return centre


@router.patch("/centres/{centre_id}", response_model=CentreOut)
async def update_centre(centre_id: int, body: CentreUpdate, db: DB, principal: OwnerPrincipal) -> Centre:
    centre = await db.get(Centre, centre_id)
    if centre is None:
        raise not_found("Centre")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(centre, field, value)
    audit(db, principal, "centre_updated", "centre", centre.id, **body.model_dump(exclude_unset=True))
    await db.commit()
    return centre


# ---------- courses ----------
async def _course_out(db: DB, course: Course) -> CourseOut:
    count = await db.scalar(select(func.count()).where(Module.course_id == course.id)) or 0
    return CourseOut(
        id=course.id,
        code=course.code,
        name=course.name,
        description=course.description,
        is_active=course.is_active,
        module_count=count,
    )


@router.get("/courses", response_model=list[CourseOut])
async def list_courses(db: DB, principal: CurrentPrincipal) -> list[CourseOut]:
    counts = dict((await db.execute(select(Module.course_id, func.count()).group_by(Module.course_id))).all())
    courses = await db.scalars(select(Course).order_by(Course.code))
    return [
        CourseOut(
            id=c.id,
            code=c.code,
            name=c.name,
            description=c.description,
            is_active=c.is_active,
            module_count=counts.get(c.id, 0),
        )
        for c in courses
    ]


@router.get("/courses/{course_id}", response_model=CourseDetail)
async def get_course(course_id: int, db: DB, principal: CurrentPrincipal) -> CourseDetail:
    course = await db.get(Course, course_id)
    if course is None:
        raise not_found("Course")
    modules = list(
        await db.scalars(select(Module).where(Module.course_id == course_id).order_by(Module.sequence, Module.code))
    )
    base = await _course_out(db, course)
    return CourseDetail(**base.model_dump(), modules=[ModuleOut.model_validate(m) for m in modules])


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
async def create_course(body: CourseIn, db: DB, principal: OwnerPrincipal) -> CourseOut:
    course = Course(code=body.code.upper(), name=body.name, description=body.description)
    db.add(course)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise conflict("A course with this code already exists") from None
    audit(db, principal, "course_created", "course", course.id, code=course.code)
    await db.commit()
    return await _course_out(db, course)


@router.patch("/courses/{course_id}", response_model=CourseOut)
async def update_course(course_id: int, body: CourseUpdate, db: DB, principal: OwnerPrincipal) -> CourseOut:
    course = await db.get(Course, course_id)
    if course is None:
        raise not_found("Course")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(course, field, value)
    audit(db, principal, "course_updated", "course", course.id, **body.model_dump(exclude_unset=True))
    await db.commit()
    return await _course_out(db, course)


# ---------- modules ----------
@router.post("/courses/{course_id}/modules", response_model=ModuleOut, status_code=status.HTTP_201_CREATED)
async def create_module(course_id: int, body: ModuleIn, db: DB, principal: OwnerPrincipal) -> Module:
    if await db.get(Course, course_id) is None:
        raise not_found("Course")
    module = Module(course_id=course_id, **body.model_dump())
    module.code = module.code.upper()
    db.add(module)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise conflict("This course already has a module with this code") from None

    # Existing active batches of the course get the new module too.
    batch_ids = await db.scalars(select(Batch.id).where(Batch.course_id == course_id, Batch.is_active.is_(True)))
    for batch_id in batch_ids:
        db.add(ModuleOffering(batch_id=batch_id, module_id=module.id))

    audit(db, principal, "module_created", "module", module.id, course_id=course_id, code=module.code)
    await db.commit()
    return module


@router.patch("/modules/{module_id}", response_model=ModuleOut)
async def update_module(module_id: int, body: ModuleUpdate, db: DB, principal: OwnerPrincipal) -> Module:
    module = await db.get(Module, module_id)
    if module is None:
        raise not_found("Module")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(module, field, value)
    audit(db, principal, "module_updated", "module", module.id, **body.model_dump(exclude_unset=True))
    await db.commit()
    return module
