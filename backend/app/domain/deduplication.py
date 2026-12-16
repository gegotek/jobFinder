import hashlib
import re
from collections.abc import Iterable

from app.domain.normalization import fold_text, normalize_city, title_seniority, title_tokens
from app.domain.offer import Seniority, WorkMode

MATCH_KEY_VERSION = "1"

_SUFFIXES = (
    re.compile(r"[\s,]+sp\.?\s*z\.?\s*o\.?\s*o\.?\s*$"),
    re.compile(r"[\s,]+p\.?\s*s\.?\s*a\.?\s*$"),
    re.compile(r"[\s,]+s\.?\s*a\.?\s*$"),
    re.compile(r"[\s,]+g\.?\s*m\.?\s*b\.?\s*h\.?\s*$"),
    re.compile(r"[\s,]+l\.?\s*t\.?\s*d\.?\s*$"),
    re.compile(r"[\s,]+i\.?\s*n\.?\s*c\.?\s*$"),
    re.compile(r"[\s,]+sp\.?\s*k\.?\s*$"),
)
_DROPPED_TITLE_TOKENS = frozenset(
    {"intern", "junior", "mid", "regular", "senior", "staff", "lead", "principal", "expert"}
)


def match_key(company: str, title: str, work_mode: WorkMode, locations: Iterable[str]) -> str:
    payload = "|".join(
        (
            MATCH_KEY_VERSION,
            _company_norm(company),
            _title_norm(title),
            _location_part(work_mode, locations),
        )
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def grouping_seniority(seniority: Seniority, title: str) -> Seniority:
    named = title_seniority(title)
    if named is not Seniority.UNKNOWN:
        return named
    return seniority


def group_seniority(own: Seniority, others: Iterable[Seniority]) -> Seniority:
    if own is not Seniority.UNKNOWN:
        return own
    known = {level for level in others if level is not Seniority.UNKNOWN}
    if len(known) == 1:
        return next(iter(known))
    return Seniority.UNKNOWN


def group_key(match_key: str, seniority: Seniority) -> str:
    return f"{match_key}:{seniority.value}"


def _company_norm(company: str) -> str:
    current = " ".join(fold_text(company).split())
    removed = True
    while removed:
        removed = False
        for pattern in _SUFFIXES:
            updated = " ".join(pattern.sub("", current).split()).strip(" ,")
            if updated and updated != current:
                current = updated
                removed = True
                break
    return current


def _title_norm(title: str) -> str:
    kept = [token for token in title_tokens(title) if token not in _DROPPED_TITLE_TOKENS]
    return " ".join(sorted(set(kept)))


def _location_part(work_mode: WorkMode, locations: Iterable[str]) -> str:
    if work_mode is WorkMode.REMOTE:
        return "remote"
    return ",".join(sorted({normalize_city(city) for city in locations}))
