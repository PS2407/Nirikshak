"""Batches, their module offerings, faculty assignment and students."""

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.core.deps import DB, CurrentPrincipal, forbidden, not_found
from app.core.principal import Principal
from app.models import (
    Batch,
    Centre,
    Course,
    Enrollment,
    EnrollmentStatus,
    FacultyAssignment,
    Module,
    ModuleOffering,
    Role,
    RoleAssignment,
    User,
)
from app.schemas.common import (
    BatchDetail,
    BatchIn,
    BatchOut,
    BatchUpdate,
    BulkCredential,
    BulkRowError,
    BulkUploadResult,
    CreatedAccount,
    FacultySet,
    OfferingOut,
    OfferingUpdate,
    StudentCreate,
    StudentRow,
    UserBrief,
)
from app.services.access import can_create_batch, can_manage_batch, can_view_batch, visible_batches
from app.services.accounts import bad_request, conflict, lookup_names, normalise_email, user_out
from app.services.audit import audit
from app.services.students import (
    AddOutcome,
    StudentConflict,
    StudentInput,
    add_student,
    hash_many,
    new_temp_passwords,
    parse_student_sheet,
    template_workbook,
)

router = APIRouter(tags=["batches"])


async def _student_counts(db: DB, batch_ids: list[int]) -> dict[int, int]:
    if not batch_ids:
        return {}
    rows = await db.execute(
        select(Enrollment.batch_id, func.count())
        .where(Enrollment.batch_id.in_(batch_ids), Enrollment.status == EnrollmentStatus.ACTIVE)
        .group_by(Enrollment.batch_id)
    )
    return dict(rows.all())


def _batch_out(batch: Batch, principal: Principal, student_count: int) -> BatchOut:
    return BatchOut(
        id=batch.id,
        centre_id=batch.centre_id,
        centre_name=batch.centre.name,
        course_id=batch.course_id,
        course_code=batch.course.code,
        course_name=batch.course.name,
        name=batch.name,
        mode=batch.mode,
        start_date=batch.start_date,
        end_date=batch.end_date,
        is_active=batch.is_active,
        student_count=student_count,
        can_manage=can_manage_batch(principal, batch),
    )


async def _load_batch(db: DB, batch_id: int) -> Batch:
    batch = await db.scalar(
        select(Batch).options(selectinload(Batch.centre), selectinload(Batch.course)).where(Batch.id == batch_id)
    )
    if batch is None:
        raise not_found("Batch")
    return batch


async def _viewable_batch(db: DB, principal: Principal, batch_id: int) -> Batch:
    batch = await _load_batch(db, batch_id)
    if not await can_view_batch(db, principal, batch):
        raise not_found("Batch")  # do not reveal batches outside the user's scope
    return batch


async def _managed_batch(db: DB, principal: Principal, batch_id: int) -> Batch:
    batch = await _viewable_batch(db, principal, batch_id)
    if not can_manage_batch(principal, batch):
        raise forbidden("Only the owner or this course's module lead can change this batch")
    return batch


def _staff_can_see_students(principal: Principal) -> bool:
    return principal.is_staff


# ---------- batches ----------
@router.get("/batches", response_model=list[BatchOut])
async def list_batches(
    db: DB,
    principal: CurrentPrincipal,
    centre_id: int | None = None,
    course_id: int | None = None,
    active: bool | None = None,
) -> list[BatchOut]:
    query = visible_batches(principal).options(selectinload(Batch.centre), selectinload(Batch.course))
    if centre_id is not None:
        query = query.where(Batch.centre_id == centre_id)
    if course_id is not None:
        query = query.where(Batch.course_id == course_id)
    if active is not None:
        query = query.where(Batch.is_active.is_(active))
    batches = list(await db.scalars(query.order_by(Batch.start_date.desc(), Batch.id.desc())))
    counts = await _student_counts(db, [b.id for b in batches])
    return [_batch_out(b, principal, counts.get(b.id, 0)) for b in batches]


@router.post("/batches", response_model=BatchDetail, status_code=status.HTTP_201_CREATED)
async def create_batch(body: BatchIn, db: DB, principal: CurrentPrincipal) -> BatchDetail:
    if not can_create_batch(principal, body.centre_id, body.course_id):
        raise forbidden("Only the owner or this course's module lead can create its batches")
    if await db.get(Centre, body.centre_id) is None:
        raise bad_request("Centre not found")
    course = await db.get(Course, body.course_id)
    if course is None or not course.is_active:
        raise bad_request("Course not found or inactive")

    batch = Batch(**body.model_dump())
    db.add(batch)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise conflict("A batch with this name already exists for this course at this centre") from None

    modules = await db.scalars(select(Module).where(Module.course_id == body.course_id, Module.is_active.is_(True)))
    for module in modules:
        db.add(ModuleOffering(batch_id=batch.id, module_id=module.id))
    audit(db, principal, "batch_created", "batch", batch.id, name=batch.name, course_id=batch.course_id)
    await db.commit()
    return await get_batch(batch.id, db, principal)


@router.get("/batches/{batch_id}", response_model=BatchDetail)
async def get_batch(batch_id: int, db: DB, principal: CurrentPrincipal) -> BatchDetail:
    batch = await _viewable_batch(db, principal, batch_id)
    offerings = list(
        await db.scalars(
            select(ModuleOffering)
            .options(
                selectinload(ModuleOffering.module),
                selectinload(ModuleOffering.faculty).selectinload(FacultyAssignment.user),
            )
            .where(ModuleOffering.batch_id == batch.id)
        )
    )
    offerings.sort(key=lambda o: (o.module.sequence, o.module.code))
    counts = await _student_counts(db, [batch.id])
    return BatchDetail(
        **_batch_out(batch, principal, counts.get(batch.id, 0)).model_dump(),
        offerings=[
            OfferingOut(
                id=o.id,
                module_id=o.module_id,
                module_code=o.module.code,
                module_name=o.module.name,
                sequence=o.module.sequence,
                start_date=o.start_date,
                end_date=o.end_date,
                faculty=[UserBrief.model_validate(fa.user) for fa in o.faculty],
            )
            for o in offerings
        ],
    )


@router.patch("/batches/{batch_id}", response_model=BatchDetail)
async def update_batch(batch_id: int, body: BatchUpdate, db: DB, principal: CurrentPrincipal) -> BatchDetail:
    batch = await _managed_batch(db, principal, batch_id)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(batch, field, value)
    if batch.end_date and batch.end_date < batch.start_date:
        raise bad_request("End date cannot be before start date")
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise conflict("A batch with this name already exists for this course at this centre") from None
    audit(db, principal, "batch_updated", "batch", batch.id, **{k: str(v) for k, v in changes.items()})
    await db.commit()
    return await get_batch(batch.id, db, principal)


# ---------- module offerings ----------
async def _managed_offering(db: DB, principal: Principal, offering_id: int) -> ModuleOffering:
    offering = await db.get(ModuleOffering, offering_id)
    if offering is None:
        raise not_found("Module offering")
    await _managed_batch(db, principal, offering.batch_id)
    return offering


@router.patch("/offerings/{offering_id}", response_model=BatchDetail)
async def update_offering(offering_id: int, body: OfferingUpdate, db: DB, principal: CurrentPrincipal) -> BatchDetail:
    offering = await _managed_offering(db, principal, offering_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(offering, field, value)
    if offering.start_date and offering.end_date and offering.end_date < offering.start_date:
        raise bad_request("End date cannot be before start date")
    await db.commit()
    return await get_batch(offering.batch_id, db, principal)


@router.put("/offerings/{offering_id}/faculty", response_model=BatchDetail)
async def set_offering_faculty(offering_id: int, body: FacultySet, db: DB, principal: CurrentPrincipal) -> BatchDetail:
    offering = await _managed_offering(db, principal, offering_id)
    batch = await db.get(Batch, offering.batch_id)
    wanted = set(body.user_ids)
    if wanted:
        eligible = set(
            await db.scalars(
                select(RoleAssignment.user_id)
                .join(User, User.id == RoleAssignment.user_id)
                .where(
                    RoleAssignment.user_id.in_(wanted),
                    RoleAssignment.role == Role.FACULTY,
                    RoleAssignment.centre_id == batch.centre_id,
                    User.is_active.is_(True),
                )
            )
        )
        if wanted - eligible:
            raise bad_request("Only active faculty of this centre can be assigned")

    current = {
        fa.user_id: fa
        for fa in await db.scalars(select(FacultyAssignment).where(FacultyAssignment.offering_id == offering.id))
    }
    for user_id, assignment in current.items():
        if user_id not in wanted:
            await db.delete(assignment)
    for user_id in wanted - current.keys():
        db.add(FacultyAssignment(offering_id=offering.id, user_id=user_id))
    audit(db, principal, "faculty_assigned", "module_offering", offering.id, user_ids=sorted(wanted))
    await db.commit()
    return await get_batch(offering.batch_id, db, principal)


# ---------- students ----------
@router.get("/batches/{batch_id}/students", response_model=list[StudentRow])
async def list_students(batch_id: int, db: DB, principal: CurrentPrincipal) -> list[StudentRow]:
    batch = await _viewable_batch(db, principal, batch_id)
    if not _staff_can_see_students(principal):
        raise forbidden()
    rows = await db.execute(
        select(User, Enrollment.status)
        .join(Enrollment, Enrollment.user_id == User.id)
        .where(Enrollment.batch_id == batch.id)
        .order_by(User.prn, User.full_name)
    )
    return [
        StudentRow(
            user_id=u.id,
            prn=u.prn,
            full_name=u.full_name,
            email=u.email,
            phone=u.phone,
            is_active=u.is_active,
            enrollment_status=status_.value,
            last_login_at=u.last_login_at,
        )
        for u, status_ in rows.all()
    ]


@router.post("/batches/{batch_id}/students", response_model=CreatedAccount, status_code=status.HTTP_201_CREATED)
async def create_student(batch_id: int, body: StudentCreate, db: DB, principal: CurrentPrincipal) -> CreatedAccount:
    batch = await _managed_batch(db, principal, batch_id)
    data = StudentInput(
        prn=body.prn, full_name=body.full_name, email=normalise_email(str(body.email)), phone=body.phone
    )
    try:
        outcome, user, temp = await add_student(db, batch, data)
    except StudentConflict as exc:
        raise conflict(str(exc)) from None
    if outcome == AddOutcome.ALREADY_ENROLLED:
        raise conflict("This student is already enrolled in the batch")
    await db.flush()
    audit(db, principal, f"student_{outcome.value}", "user", user.id, batch_id=batch.id)
    await db.commit()
    await db.refresh(user, ["roles"])
    centres, courses = await lookup_names(db)
    return CreatedAccount(user=user_out(user, centres, courses), temporary_password=temp)


@router.post("/batches/{batch_id}/students/bulk", response_model=BulkUploadResult)
async def bulk_upload_students(
    batch_id: int,
    db: DB,
    principal: CurrentPrincipal,
    file: Annotated[UploadFile, File(description="Excel .xlsx made from the template")],
    dry_run: Annotated[bool, Query(description="Check the file without saving anything")] = False,
) -> BulkUploadResult:
    batch = await _managed_batch(db, principal, batch_id)
    content = await file.read()
    try:
        parsed, columns = parse_student_sheet(content)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None

    valid = [p for p in parsed if p.data is not None]
    passwords = new_temp_passwords(len(valid))
    # A dry run never stores anything, so it skips the (slow) password hashing.
    hashes = ["dry-run"] * len(valid) if dry_run else await hash_many(passwords)

    errors = [BulkRowError(row=p.row, message=p.error) for p in parsed if p.error]
    credentials: list[BulkCredential] = []
    tally = {o: 0 for o in AddOutcome}
    for p, pw, h in zip(valid, passwords, hashes, strict=True):
        try:
            async with db.begin_nested():
                outcome, user, temp = await add_student(db, batch, p.data, password_hash=h, password=pw)
        except StudentConflict as exc:
            errors.append(BulkRowError(row=p.row, message=str(exc)))
            continue
        except IntegrityError:
            errors.append(BulkRowError(row=p.row, message="Conflicts with an existing account"))
            continue
        tally[outcome] += 1
        if outcome == AddOutcome.CREATED and not dry_run:
            credentials.append(
                BulkCredential(prn=p.data.prn, full_name=p.data.full_name, email=p.data.email, temporary_password=temp)
            )

    if dry_run:
        await db.rollback()
    else:
        audit(
            db,
            principal,
            "students_bulk_uploaded",
            "batch",
            batch.id,
            created=tally[AddOutcome.CREATED],
            enrolled_existing=tally[AddOutcome.ENROLLED_EXISTING],
            errors=len(errors),
        )
        await db.commit()

    errors.sort(key=lambda e: e.row)
    return BulkUploadResult(
        dry_run=dry_run,
        total_rows=len(parsed),
        created=tally[AddOutcome.CREATED],
        enrolled_existing=tally[AddOutcome.ENROLLED_EXISTING],
        already_enrolled=tally[AddOutcome.ALREADY_ENROLLED],
        errors=errors,
        credentials=credentials,
        columns=columns,
    )


@router.get("/students/template.xlsx", response_class=Response)
async def student_template(principal: CurrentPrincipal) -> Response:
    if not principal.is_staff:
        raise forbidden()
    return Response(
        content=template_workbook(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="nirikshak-students-template.xlsx"'},
    )


@router.patch("/batches/{batch_id}/students/{user_id}", response_model=StudentRow)
async def set_enrollment_status(
    batch_id: int,
    user_id: int,
    db: DB,
    principal: CurrentPrincipal,
    enrollment_status: Annotated[EnrollmentStatus, Query(alias="status")],
) -> StudentRow:
    batch = await _managed_batch(db, principal, batch_id)
    enrollment = await db.scalar(
        select(Enrollment).where(Enrollment.batch_id == batch.id, Enrollment.user_id == user_id)
    )
    if enrollment is None:
        raise not_found("Enrollment")
    enrollment.status = enrollment_status
    audit(
        db, principal, "enrollment_status_changed", "user", user_id, batch_id=batch.id, status=enrollment_status.value
    )
    await db.commit()
    user = await db.get(User, user_id)
    return StudentRow(
        user_id=user.id,
        prn=user.prn,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        is_active=user.is_active,
        enrollment_status=enrollment.status.value,
        last_login_at=user.last_login_at,
    )
