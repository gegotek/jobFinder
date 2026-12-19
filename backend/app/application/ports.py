from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from app.domain.offer import ContractType, JobOffer, Seniority, WorkMode
from app.domain.profile import Profile
from app.domain.scoring import Score


class ImportPathError(Exception):
    """The chosen file escapes the import directory. No sync run is started."""


class ProviderOptionsError(ValueError):
    """The provider name or its options are not usable. No sync run is started."""


class ImportFileError(Exception):
    """The file is missing, unreadable, or not an import envelope."""


class RecordError(Exception):
    """One offer record cannot be normalized. Any such error fails the whole run."""


@dataclass(frozen=True)
class RawOffer:
    source: str | None
    external_id: str | None
    payload: object


@dataclass(frozen=True)
class FetchedBatch:
    snapshot: bool
    offers: tuple[RawOffer, ...]


class JobProvider(Protocol):
    name: str

    def fetch(self) -> FetchedBatch: ...

    def normalize(self, raw: RawOffer) -> JobOffer: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class UpsertOutcome(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    UNCHANGED = "unchanged"


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@dataclass(frozen=True)
class UpsertResult:
    offer_id: int
    outcome: UpsertOutcome
    match_key: str
    previous_match_key: str | None


@dataclass(frozen=True)
class RecordFailure:
    source: str | None
    external_id: str | None
    error: str


@dataclass(frozen=True)
class SyncRun:
    id: int
    provider: str
    sources: tuple[str, ...]
    status: RunStatus
    fetched: int
    created: int
    updated: int
    unchanged: int
    deactivated: int
    errors: tuple[RecordFailure, ...]
    started_at: datetime
    finished_at: datetime | None


@dataclass(frozen=True)
class StoredOffer:
    id: int
    offer: JobOffer
    match_key: str
    group_key: str
    is_active: bool
    last_seen_at: datetime
    expires_at: datetime | None


@dataclass(frozen=True)
class StoredProfile:
    id: int
    profile: Profile


class OfferStatus(StrEnum):
    SAVED = "saved"
    APPLIED = "applied"
    REJECTED = "rejected"
    HIDDEN = "hidden"


class OfferSort(StrEnum):
    SCORE = "score"
    SCORE_DESC = "-score"
    PUBLISHED_AT = "published_at"
    PUBLISHED_AT_DESC = "-published_at"
    SALARY = "salary"
    SALARY_DESC = "-salary"


@dataclass(frozen=True)
class Page[T]:
    items: tuple[T, ...]
    total: int
    page: int
    page_size: int


@dataclass(frozen=True)
class OfferQuery:
    q: str | None = None
    skills: tuple[str, ...] = ()
    seniority: tuple[Seniority, ...] = ()
    work_mode: tuple[WorkMode, ...] = ()
    location: str | None = None
    contract: ContractType | None = None
    salary_min: int | None = None
    sources: tuple[str, ...] = ()
    min_score: int | None = None
    statuses: tuple[OfferStatus | None, ...] | None = None
    include_inactive: bool = False
    sort: OfferSort = OfferSort.SCORE_DESC
    page: int = 1
    page_size: int = 25


DEFAULT_STATUSES: frozenset[OfferStatus | None] = frozenset(
    {None, OfferStatus.SAVED, OfferStatus.APPLIED, OfferStatus.REJECTED}
)


@dataclass(frozen=True)
class SearchCriteria:
    words: tuple[str, ...]
    skills: tuple[str, ...]
    seniority: tuple[Seniority, ...]
    work_mode: tuple[WorkMode, ...]
    location: str | None
    contract: ContractType
    salary_min: int | None
    sources: tuple[str, ...]
    min_score: int | None
    statuses: frozenset[OfferStatus | None]
    include_inactive: bool
    sort: OfferSort
    page: int
    page_size: int


@dataclass(frozen=True)
class DuplicateRef:
    id: int
    source: str
    url: str


@dataclass(frozen=True)
class GroupView:
    id: int
    offer: JobOffer
    score: int
    status: OfferStatus | None
    group_key: str
    live: bool
    duplicates: tuple[DuplicateRef, ...]


@dataclass(frozen=True)
class ProviderInfo:
    name: str
    snapshot: bool
    options: tuple[str, ...]


@dataclass(frozen=True)
class OfferView:
    id: int
    offer: JobOffer
    score: Score
    status: OfferStatus | None
    note: str | None
    group_key: str
    live: bool
    first_seen_at: datetime
    last_seen_at: datetime
    duplicates: tuple[DuplicateRef, ...]


class OfferRepository(Protocol):
    def transaction(self) -> AbstractContextManager[None]: ...

    def upsert(
        self, offer: JobOffer, seen_at: datetime, expires_at: datetime | None
    ) -> UpsertResult: ...

    def regroup(self, match_keys: Sequence[str]) -> None: ...

    def deactivate_missing(self, sources: set[str], seen: set[tuple[str, str]]) -> int: ...

    def start_run(self, provider: str, started_at: datetime) -> int: ...

    def finish_run(
        self,
        run_id: int,
        *,
        status: RunStatus,
        sources: tuple[str, ...],
        fetched: int,
        created: int,
        updated: int,
        unchanged: int,
        deactivated: int,
        errors: tuple[RecordFailure, ...],
        finished_at: datetime,
    ) -> SyncRun: ...

    def stored_offers(self, match_keys: Sequence[str] | None = None) -> tuple[StoredOffer, ...]: ...

    def active_profile(self) -> StoredProfile | None: ...

    def save_profile(self, profile: Profile, updated_at: datetime) -> StoredProfile: ...

    def save_scores(
        self, profile_id: int, scored: Sequence[tuple[int, Score]], computed_at: datetime
    ) -> None: ...

    def rekey(self) -> int: ...

    def search(
        self, criteria: SearchCriteria, profile_id: int, now: datetime
    ) -> Page[GroupView]: ...

    def has_outdated_scores(self, profile_id: int, version: str) -> bool: ...

    def set_state(
        self,
        offer_id: int,
        status: OfferStatus,
        note: str | None,
        updated_at: datetime,
    ) -> bool: ...

    def get(self, offer_id: int, profile_id: int, now: datetime) -> OfferView | None: ...

    def clear_state(self, offer_id: int) -> bool: ...

    def sync_runs(self, page: int, page_size: int) -> Page[SyncRun]: ...

    def sync_run(self, run_id: int) -> SyncRun | None: ...
