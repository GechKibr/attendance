from fastapi import APIRouter, Depends

from app.core.deps import DbSession, require_permission
from app.schemas.audit import AuditLogOut, AuditLogQuery
from app.services import audit_service

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/logs", response_model=list[AuditLogOut])
def list_audit_logs(
    db: DbSession,
    query: AuditLogQuery = Depends(),
    _: object = Depends(require_permission("audit", "read")),
):
    return audit_service.list_logs(
        db,
        user_id=query.user_id,
        action=query.action,
        entity_type=query.entity_type,
        since=query.since,
        until=query.until,
        limit=query.size,
        offset=query.offset,
    )
