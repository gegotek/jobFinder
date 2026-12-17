from datetime import datetime, timedelta


def effective_expiry(
    source_expires_at: datetime | None,
    last_seen_at: datetime,
    ttl: timedelta | None,
) -> datetime | None:
    ttl_at = None if ttl is None else last_seen_at + ttl
    deadlines = [moment for moment in (source_expires_at, ttl_at) if moment is not None]
    if not deadlines:
        return None
    return min(deadlines)


def is_live(is_active: bool, expires_at: datetime | None, now: datetime) -> bool:
    if not is_active:
        return False
    return expires_at is None or expires_at > now
