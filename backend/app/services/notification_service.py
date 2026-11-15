"""In-app notifications and the monitoring checks that create them."""

from datetime import datetime, timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.clock import as_utc, utcnow
from app.models.associations import role_permissions, user_roles
from app.models.device import Device
from app.models.enums import ScanResult
from app.models.notification import Notification
from app.models.permission import Permission
from app.models.scan_log import ScanLog
from app.models.user import User


def notify_user(
    db: Session,
    user_id: int,
    type: str,
    title: str,
    body: str | None = None,
    data: dict | None = None,
) -> Notification:
    n = Notification(
        user_id=user_id, type=type, title=title[:200], body=body, data=data
    )
    db.add(n)
    return n


def users_with_permission(db: Session, resource: str, action: str) -> list[User]:
    has_perm = (
        select(1)
        .select_from(user_roles)
        .join(role_permissions, role_permissions.c.role_id == user_roles.c.role_id)
        .join(Permission, Permission.id == role_permissions.c.permission_id)
        .where(
            user_roles.c.user_id == User.id,
            Permission.resource == resource,
            Permission.action == action,
        )
        .exists()
    )
    stmt = select(User).where(
        User.active.is_(True), or_(User.is_superuser.is_(True), has_perm)
    )
    return list(db.scalars(stmt))


def notify_permission_holders(
    db: Session,
    resource: str,
    action: str,
    type: str,
    title: str,
    body: str | None = None,
    data: dict | None = None,
    exclude_user_id: int | None = None,
    dedupe_hours: float | None = None,
) -> int:
    """Notify every active user who holds resource:action. Returns how many were notified."""
    count = 0
    for user in users_with_permission(db, resource, action):
        if user.id == exclude_user_id:
            continue
        if dedupe_hours is not None and _recently_notified(
            db, user.id, type, title, dedupe_hours
        ):
            continue
        notify_user(db, user.id, type, title, body, data)
        count += 1
    return count


def _recently_notified(
    db: Session, user_id: int, type: str, title: str, hours: float
) -> bool:
    since = utcnow() - timedelta(hours=hours)
    stmt = (
        select(Notification.id)
        .where(
            Notification.user_id == user_id,
            Notification.type == type,
            Notification.title == title[:200],
            Notification.created_at >= since,
        )
        .limit(1)
    )
    return db.scalar(stmt) is not None


def list_for_user(
    db: Session,
    user_id: int,
    unread_only: bool = False,
    limit: int = 50,
    offset: int = 0,
):
    stmt = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    return list(
        db.scalars(
            stmt.order_by(Notification.id.desc()).limit(min(limit, 200)).offset(offset)
        )
    )


def unread_count(db: Session, user_id: int) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        )
        or 0
    )


def mark_read(db: Session, user_id: int, notification_id: int) -> bool:
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user_id:  # users can only touch their own
        return False
    if n.read_at is None:
        n.read_at = utcnow()
        db.commit()
    return True


def mark_all_read(db: Session, user_id: int) -> int:
    res = db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        .values(read_at=utcnow())
    )
    db.commit()
    return res.rowcount


def purge_old(db: Session, days: int = 90) -> int:
    from sqlalchemy import delete

    res = db.execute(
        delete(Notification).where(
            Notification.created_at < utcnow() - timedelta(days=days)
        )
    )
    db.commit()
    return res.rowcount


# ------------------------------------------------------------------ monitoring checks (called by jobs)
def check_offline_devices(
    db: Session, offline_minutes: int = 10, now: datetime | None = None
) -> list[Device]:
    """Notify device managers about active kiosks that stopped reporting. Dedupes for 6 hours."""
    now = now or utcnow()
    cutoff = now - timedelta(minutes=offline_minutes)
    offline = []
    for d in db.scalars(select(Device).where(Device.active.is_(True))):
        if d.last_seen_at is None or as_utc(d.last_seen_at) < cutoff:
            offline.append(d)
            notify_permission_holders(
                db,
                "device",
                "manage",
                "device.offline",
                f"Device offline: {d.name}",
                body=f"No signal for more than {offline_minutes} minutes.",
                data={"device_id": d.id},
                dedupe_hours=6,
            )
    db.commit()
    return offline


def check_unknown_face_spikes(
    db: Session,
    window_minutes: int = 15,
    threshold: int = 10,
    now: datetime | None = None,
) -> int:
    """Notify admins when many unknown/liveness-failed scans happen in a short window."""
    now = now or utcnow()
    since = now - timedelta(minutes=window_minutes)
    bad = [ScanResult.UNKNOWN_FACE, ScanResult.LIVENESS_FAILED]
    count = (
        db.scalar(
            select(func.count())
            .select_from(ScanLog)
            .where(ScanLog.scanned_at >= since, ScanLog.result.in_(bad))
        )
        or 0
    )
    if count >= threshold:
        notify_permission_holders(
            db,
            "audit",
            "read",
            "scan.suspicious",
            "Many failed face scans",
            body=f"{count} unknown or spoof-suspected scans in the last {window_minutes} minutes.",
            data={"count": count},
            dedupe_hours=1,
        )
        db.commit()
    return count
