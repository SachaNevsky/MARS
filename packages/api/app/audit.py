# packages/api/app/audit.py

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from shared.models import AuditLog


async def log_action(
    db: AsyncSession,
    *,
    user_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: str,
    ip_address: str | None = None,
) -> None:
    """Record a significant user action. Caller commits."""
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            ip_address=ip_address,
        )
    )
