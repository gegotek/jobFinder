from datetime import datetime, timedelta

from app.domain.lifecycle import effective_expiry, is_live

SEEN = datetime(2026, 1, 1)
NOW = datetime(2026, 6, 1)
TTL = timedelta(days=30)


def test_effective_expiry_picks_the_earlier_date() -> None:
    source = SEEN + timedelta(days=10)
    ttl_deadline = SEEN + TTL

    assert effective_expiry(source, SEEN, TTL) == source
    assert effective_expiry(SEEN + timedelta(days=40), SEEN, TTL) == ttl_deadline


def test_effective_expiry_uses_whichever_date_exists() -> None:
    source = datetime(2026, 3, 1)

    assert effective_expiry(source, SEEN, None) == source
    assert effective_expiry(None, SEEN, TTL) == SEEN + TTL
    assert effective_expiry(None, SEEN, None) is None


def test_live_offer_is_active_and_not_yet_expired() -> None:
    assert is_live(True, None, NOW) is True
    assert is_live(True, NOW + timedelta(seconds=1), NOW) is True
    assert is_live(True, NOW, NOW) is False
    assert is_live(False, None, NOW) is False
    assert is_live(False, NOW + timedelta(days=1), NOW) is False
