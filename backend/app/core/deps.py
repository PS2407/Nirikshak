from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.principal import Principal
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User

DB = Annotated[AsyncSession, Depends(get_db)]

_UNAUTHENTICATED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not logged in",
    headers={"WWW-Authenticate": "Bearer"},
)


def _token_from_request(request: Request) -> str | None:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return request.cookies.get(get_settings().session_cookie_name)


async def get_principal_allow_password_change(request: Request, db: DB) -> Principal:
    """Authenticated user, even if they still have to change their temporary password."""
    token = _token_from_request(request)
    if not token:
        raise _UNAUTHENTICATED
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise _UNAUTHENTICATED
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise _UNAUTHENTICATED from None

    user = await db.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))
    if user is None or not user.is_active or payload.get("ver") != user.token_version:
        raise _UNAUTHENTICATED
    return Principal.from_user(user)


async def get_principal(
    principal: Annotated[Principal, Depends(get_principal_allow_password_change)],
) -> Principal:
    """Authenticated user who has already replaced their temporary password."""
    if principal.user.must_change_password:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must change your temporary password first",
            headers={"X-Password-Change-Required": "true"},
        )
    return principal


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


def forbidden(detail: str = "You do not have permission to do this") -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def not_found(what: str = "Item") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")


def require_owner(principal: CurrentPrincipal) -> Principal:
    if not principal.is_owner:
        raise forbidden("Only the platform owner can do this")
    return principal


OwnerPrincipal = Annotated[Principal, Depends(require_owner)]
