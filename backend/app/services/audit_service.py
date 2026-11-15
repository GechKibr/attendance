"""Write and read the audit trail (who changed what)."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def log(
    db: Session,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | str | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Adds an audit row to the CURRENT transaction (so it commits/rolls back with the change)."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=None if entity_id is None else str(entity_id),
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def list_logs(
    db: Session,
    *,
    entity_type: str | None = None,
    entity_id: int | str | None = None,
    user_id: int | None = None,
    action: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[AuditLog]:
    stmt = select(AuditLog)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == str(entity_id))
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if since:
        stmt = stmt.where(AuditLog.created_at >= since)
    if until:
        stmt = stmt.where(AuditLog.created_at < until)
    stmt = (
        stmt.order_by(AuditLog.id.desc())
        .limit(min(max(limit, 1), 500))
        .offset(max(offset, 0))
    )
    return list(db.scalars(stmt))
