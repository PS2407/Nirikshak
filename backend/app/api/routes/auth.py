from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.deps import DB, get_principal_allow_password_change
from app.core.principal import Principal
from app.core.security import (
    PasswordPolicyError,
    create_access_token,
    hash_password,
    validate_password,
    verify_password,
)
from app.models import User
from app.schemas.common import ChangePasswordRequest, LoginRequest, MeOut
from app.services.accounts import lookup_names, role_out
from app.services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])

# Compared against when the username does not exist, so the response time does not reveal it.
_DUMMY_HASH = hash_password("timing-equaliser-1")


def _set_session_cookie(response: Response, token: str, max_age: int) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


async def _me(db: DB, principal: Principal) -> MeOut:
    centres, courses = await lookup_names(db)
    user = principal.user
    return MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        prn=user.prn,
        must_change_password=user.must_change_password,
        primary_role=principal.primary_role,
        roles=[role_out(ra, centres, courses) for ra in user.roles],
    )


@router.post("/login", response_model=MeOut)
async def login(body: LoginRequest, response: Response, db: DB) -> MeOut:
    settings = get_settings()
    username = body.username.strip()
    user = await db.scalar(
        select(User)
        .options(selectinload(User.roles))
        .where(or_(func.lower(User.email) == username.lower(), User.prn == username))
    )
    invalid = HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect username or password")

    if user is None:
        verify_password(body.password, _DUMMY_HASH)
        raise invalid

    now = datetime.now(UTC)
    if user.locked_until and user.locked_until > now:
        minutes = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        raise HTTPException(
            status.HTTP_423_LOCKED,
            f"Too many failed attempts. Try again in {minutes} minute{'s' if minutes > 1 else ''}.",
        )

    if not verify_password(body.password, user.password_hash) or not user.is_active:
        user.failed_login_count += 1
        if user.failed_login_count >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            user.failed_login_count = 0
            audit(db, None, "login_locked", "user", user.id)
        await db.commit()
        raise invalid

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    await db.commit()

    token, max_age = create_access_token(user.id, user.token_version)
    _set_session_cookie(response, token, max_age)
    return await _me(db, Principal.from_user(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(get_settings().session_cookie_name, path="/")


@router.get("/me", response_model=MeOut)
async def me(db: DB, principal: Annotated[Principal, Depends(get_principal_allow_password_change)]) -> MeOut:
    return await _me(db, principal)


@router.post("/change-password", response_model=MeOut)
async def change_password(
    body: ChangePasswordRequest,
    response: Response,
    db: DB,
    principal: Annotated[Principal, Depends(get_principal_allow_password_change)],
) -> MeOut:
    user = principal.user
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    if body.new_password == body.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "New password must be different")
    try:
        validate_password(body.new_password)
    except PasswordPolicyError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None

    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.token_version += 1  # logs out other devices
    audit(db, principal, "password_changed", "user", user.id)
    await db.commit()

    token, max_age = create_access_token(user.id, user.token_version)
    _set_session_cookie(response, token, max_age)
    return await _me(db, principal)
