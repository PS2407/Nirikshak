"""Adding students to batches, one at a time or from an Excel sheet."""

import asyncio
import io
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import StrEnum

from email_validator import EmailNotValidError, validate_email
from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import TEMP_PASSWORD_ROUNDS, generate_temporary_password, hash_password
from app.models import Batch, Enrollment, EnrollmentStatus, Role, RoleAssignment, User
from app.services.accounts import new_user, normalise_email

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_ROWS = 1000

HEADER_ALIASES = {
    "prn": {"prn", "prn no", "prn number", "registration no", "registration number", "roll no", "roll number"},
    "full_name": {"full name", "name", "student name"},
    "email": {"email", "email id", "email address", "e-mail"},
    "phone": {"phone", "phone no", "mobile", "mobile no", "mobile number", "contact"},
}
TEMPLATE_HEADERS = ["PRN", "Full Name", "Email", "Phone"]


class AddOutcome(StrEnum):
    CREATED = "created"
    ENROLLED_EXISTING = "enrolled_existing"
    ALREADY_ENROLLED = "already_enrolled"


class StudentConflict(ValueError):
    pass


@dataclass
class StudentInput:
    prn: str
    full_name: str
    email: str
    phone: str | None = None


async def _find_existing(db: AsyncSession, data: StudentInput) -> User | None:
    """The account this student already has, or None. Raises if email and PRN point at different people."""
    by_email = await db.scalar(
        select(User).options(selectinload(User.roles)).where(func.lower(User.email) == data.email)
    )
    by_prn = await db.scalar(select(User).options(selectinload(User.roles)).where(User.prn == data.prn))
    if by_email is None and by_prn is None:
        return None
    if by_email is not None and by_prn is not None and by_email.id == by_prn.id:
        return by_email
    if by_email is not None and by_prn is None and by_email.prn is None:
        raise StudentConflict(f"{data.email} belongs to a staff account, not a student")
    raise StudentConflict(f"PRN {data.prn} and email {data.email} do not match the existing account")


async def add_student(
    db: AsyncSession,
    batch: Batch,
    data: StudentInput,
    password_hash: str | None = None,
    password: str | None = None,
) -> tuple[AddOutcome, User, str | None]:
    """Create the student if needed and enrol them in the batch. Does not commit."""
    existing = await _find_existing(db, data)
    if existing is None:
        user, temp = new_user(
            data.email, data.full_name, data.phone, prn=data.prn, password_hash=password_hash, password=password
        )
        user.roles.append(RoleAssignment(role=Role.STUDENT, centre_id=batch.centre_id))
        db.add(user)
        await db.flush()
        db.add(Enrollment(user_id=user.id, batch_id=batch.id))
        return AddOutcome.CREATED, user, temp

    has_student_role = any(r.role == Role.STUDENT and r.centre_id == batch.centre_id for r in existing.roles)
    if not has_student_role:
        existing.roles.append(RoleAssignment(role=Role.STUDENT, centre_id=batch.centre_id))
    enrollment = await db.scalar(
        select(Enrollment).where(Enrollment.user_id == existing.id, Enrollment.batch_id == batch.id)
    )
    if enrollment is not None:
        if enrollment.status == EnrollmentStatus.ACTIVE:
            return AddOutcome.ALREADY_ENROLLED, existing, None
        enrollment.status = EnrollmentStatus.ACTIVE
    else:
        db.add(Enrollment(user_id=existing.id, batch_id=batch.id))
    return AddOutcome.ENROLLED_EXISTING, existing, None


# ---------- Excel ----------
def _norm_header(value: object) -> str:
    return re.sub(r"[^a-z0-9 -]", "", str(value or "").strip().lower()).strip()


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # PRNs and phone numbers typed as numbers in Excel
    return str(value).strip()


@dataclass
class ParsedRow:
    row: int
    data: StudentInput | None
    error: str | None


def parse_student_sheet(content: bytes) -> list[ParsedRow]:
    """Read the first sheet. Raises ValueError for a file that cannot be used at all."""
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("File is larger than 2 MB")
    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - openpyxl raises many types for bad files
        raise ValueError("Could not read the file. Upload an .xlsx file made from the template.") from None
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = next(rows, None)
    if header is None:
        raise ValueError("The sheet is empty")

    columns: dict[str, int] = {}
    for idx, value in enumerate(header):
        name = _norm_header(value)
        for field, aliases in HEADER_ALIASES.items():
            if name in aliases and field not in columns:
                columns[field] = idx
    missing = [f for f in ("prn", "full_name", "email") if f not in columns]
    if missing:
        labels = {"prn": "PRN", "full_name": "Full Name", "email": "Email"}
        raise ValueError("Missing column(s): " + ", ".join(labels[m] for m in missing))

    parsed: list[ParsedRow] = []
    seen_prn: dict[str, int] = {}
    seen_email: dict[str, int] = {}
    for offset, values in enumerate(rows, start=2):
        values = list(values) + [None] * 10

        def get(field: str, values: list = values) -> str:
            return _cell_text(values[columns[field]]) if field in columns else ""

        prn, name, email, phone = get("prn"), get("full_name"), get("email"), get("phone")
        if not any((prn, name, email, phone)):
            continue  # blank line
        if len(parsed) >= MAX_ROWS:
            raise ValueError(f"Too many rows (maximum {MAX_ROWS} per upload)")

        error = None
        if not prn:
            error = "PRN is missing"
        elif len(prn) > 30:
            error = "PRN is too long"
        elif not name:
            error = "Full name is missing"
        elif not email:
            error = "Email is missing"
        else:
            try:
                email = normalise_email(validate_email(email, check_deliverability=False).normalized)
            except EmailNotValidError:
                error = f"Email '{email}' is not valid"
        if error is None and prn in seen_prn:
            error = f"PRN {prn} repeats row {seen_prn[prn]}"
        if error is None and email in seen_email:
            error = f"Email {email} repeats row {seen_email[email]}"
        if error is None:
            seen_prn[prn] = offset
            seen_email[email] = offset
        parsed.append(
            ParsedRow(
                row=offset,
                data=None
                if error
                else StudentInput(prn=prn, full_name=name[:200], email=email, phone=phone[:20] or None),
                error=error,
            )
        )
    wb.close()
    return parsed


def template_workbook() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Students"
    ws.append(TEMPLATE_HEADERS)
    ws.append(["250840120001", "Example Student", "example.student@example.com", "9800000000"])
    for col, width in zip("ABCD", (18, 30, 36, 16), strict=True):
        ws.column_dimensions[col].width = width
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


_hash_pool = ThreadPoolExecutor(max_workers=4)


async def hash_many(passwords: list[str]) -> list[str]:
    """bcrypt releases the GIL, so hashing in threads keeps big uploads quick."""
    loop = asyncio.get_running_loop()
    return await asyncio.gather(
        *(loop.run_in_executor(_hash_pool, hash_password, p, TEMP_PASSWORD_ROUNDS) for p in passwords)
    )


def new_temp_passwords(n: int) -> list[str]:
    return [generate_temporary_password() for _ in range(n)]
