"""First-run setup: the owner account and the starting catalogue."""

import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import PasswordPolicyError, hash_password, validate_password
from app.models import Centre, Course, Role, RoleAssignment, User

log = logging.getLogger("nirikshak.bootstrap")

STARTING_CENTRES = [("MUM", "CDAC Mumbai", "Mumbai")]
# Course codes and names as used at CDAC Mumbai; the owner can rename them or add modules later.
STARTING_COURSES = [
    ("PGCP-AC", "PGCP in Advanced Computing"),
    ("PGCP-BDA", "PGCP in Big Data Analytics"),
    ("PGCP-AI", "PGCP in Artificial Intelligence"),
    ("PGCP-HPC", "PGCP in High Performance Computing"),
]


async def owner_exists(db: AsyncSession) -> bool:
    count = await db.scalar(select(func.count()).where(RoleAssignment.role == Role.OWNER))
    return bool(count)


async def create_owner(db: AsyncSession, email: str, password: str, full_name: str) -> User:
    validate_password(password)
    email = email.strip().lower()
    if await db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise ValueError(f"An account with {email} already exists")
    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        must_change_password=False,
    )
    user.roles = [RoleAssignment(role=Role.OWNER)]
    db.add(user)
    await db.commit()
    return user


async def bootstrap_owner_from_env(db: AsyncSession) -> None:
    settings = get_settings()
    if await owner_exists(db):
        return
    if not settings.owner_email or not settings.owner_password:
        log.warning(
            "No owner account exists. Set OWNER_EMAIL and OWNER_PASSWORD, or run: python -m app.cli create-owner"
        )
        return
    try:
        await create_owner(db, settings.owner_email, settings.owner_password, settings.owner_name)
    except (PasswordPolicyError, ValueError) as exc:
        # Keep the server running; the owner can be created once the setting is fixed.
        await db.rollback()
        log.error("Owner account NOT created: %s. Fix OWNER_PASSWORD in .env and restart the backend.", exc)
        return
    log.info("Created owner account %s", settings.owner_email)


async def seed_catalogue(db: AsyncSession) -> list[str]:
    """Add the starting centre and courses if they are missing. Safe to run more than once."""
    added = []
    for code, name, city in STARTING_CENTRES:
        if not await db.scalar(select(Centre.id).where(Centre.code == code)):
            db.add(Centre(code=code, name=name, city=city))
            added.append(f"centre {code}")
    for code, name in STARTING_COURSES:
        if not await db.scalar(select(Course.id).where(Course.code == code)):
            db.add(Course(code=code, name=name))
            added.append(f"course {code}")
    await db.commit()
    return added
