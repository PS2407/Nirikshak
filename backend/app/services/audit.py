from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import Principal
from app.models import AuditLog


def audit(
    db: AsyncSession,
    actor: Principal | None,
    action: str,
    entity: str,
    entity_id: int | None = None,
    **details: object,
) -> None:
    """Add an audit record to the current transaction (committed with the change it describes)."""
    db.add(
        AuditLog(
            actor_id=actor.user.id if actor else None,
            action=action,
            entity=entity,
            entity_id=entity_id,
            details=details or None,
        )
    )
