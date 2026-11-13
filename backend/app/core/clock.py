from datetime import datetime, timezone


def utcnow() -> datetime:
    """Timezone-aware 'now' in UTC. Store UTC everywhere; convert for display only."""
    return datetime.now(timezone.utc)


def as_utc(dt: datetime) -> datetime:
    """Treat a naive datetime (some drivers drop tzinfo) as UTC; convert aware ones to UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)