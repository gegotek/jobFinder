from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import Engine, func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.application.ports import (
    DuplicateRef,
    GroupView,
    OfferStatus,
    OfferView,
    Page,
    RecordFailure,
    RunStatus,
    SearchCriteria,
    StoredOffer,
    StoredProfile,
    SyncRun,
    UpsertOutcome,
    UpsertResult,
)
from app.domain.deduplication import group_key, group_seniority, grouping_seniority
from app.domain.lifecycle import is_live
from app.domain.normalization import same_content
from app.domain.offer import JobOffer, Seniority
from app.domain.profile import Profile
from app.domain.scoring import CriterionScore, Score
from app.infrastructure.database.mapping import (
    offer_values,
    profile_from,
    profile_json,
    row_to_offer,
)
from app.infrastructure.database.models import (
    OfferRow,
    OfferScoreRow,
    ProfileRow,
    SyncRunRow,
    UserOfferStateRow,
)
from app.infrastructure.database.search import search_groups


class SqlAlchemyOfferRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._session: Session | None = None

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._session is not None:
            raise RuntimeError("a repository transaction is already open")
        with Session(self._engine) as session, session.begin():
            self._session = session
            try:
                yield
            finally:
                self._session = None

    def upsert(
        self, offer: JobOffer, seen_at: datetime, expires_at: datetime | None
    ) -> UpsertResult:
        session = self._require()
        existing = session.scalar(
            select(OfferRow).where(
                OfferRow.source == offer.source, OfferRow.external_id == offer.external_id
            )
        )
        values = offer_values(offer, seen_at, expires_at)
        if existing is None:
            row = OfferRow(first_seen_at=seen_at, **values)
            session.add(row)
            session.flush()
            return UpsertResult(
                offer_id=row.id,
                outcome=UpsertOutcome.CREATED,
                match_key=str(values["match_key"]),
                previous_match_key=None,
            )
        if same_content(row_to_offer(existing), offer):
            existing.last_seen_at = seen_at
            existing.expires_at = expires_at
            existing.is_active = True
            existing.url = offer.url
            existing.raw = dict(offer.raw)
            return UpsertResult(
                offer_id=existing.id,
                outcome=UpsertOutcome.UNCHANGED,
                match_key=existing.match_key,
                previous_match_key=existing.match_key,
            )
        previous = existing.match_key
        for name, value in values.items():
            setattr(existing, name, value)
        return UpsertResult(
            offer_id=existing.id,
            outcome=UpsertOutcome.UPDATED,
            match_key=str(values["match_key"]),
            previous_match_key=previous,
        )

    def regroup(self, match_keys: Sequence[str]) -> None:
        keys = set(match_keys)
        if not keys:
            return
        session = self._require()
        rows: list[OfferRow] = []
        key_list = list(keys)
        for start in range(0, len(key_list), 400):
            chunk = key_list[start : start + 400]
            rows.extend(session.scalars(select(OfferRow).where(OfferRow.match_key.in_(chunk))))
        grouped: dict[str, list[OfferRow]] = {}
        for row in rows:
            grouped.setdefault(row.match_key, []).append(row)
        for key, group in grouped.items():
            seniorities = [grouping_seniority(Seniority(row.seniority), row.title) for row in group]
            for row, own in zip(group, seniorities, strict=True):
                others = [
                    level
                    for other, level in zip(group, seniorities, strict=True)
                    if other.id != row.id
                ]
                row.group_key = group_key(key, group_seniority(own, others))

    def deactivate_missing(self, sources: set[str], seen: set[tuple[str, str]]) -> int:
        if not sources:
            return 0
        session = self._require()
        rows = session.scalars(
            select(OfferRow).where(OfferRow.source.in_(sources), OfferRow.is_active.is_(True))
        )
        deactivated = 0
        for row in rows:
            if (row.source, row.external_id) in seen:
                continue
            row.is_active = False
            deactivated += 1
        return deactivated

    def start_run(self, provider: str, started_at: datetime) -> int:
        with Session(self._engine) as session, session.begin():
            row = SyncRunRow(provider=provider, status=RunStatus.RUNNING, started_at=started_at)
            session.add(row)
            session.flush()
            return row.id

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
    ) -> SyncRun:
        with Session(self._engine) as session, session.begin():
            row = session.get(SyncRunRow, run_id)
            if row is None:
                raise RuntimeError(f"sync run {run_id} does not exist")
            row.status = status
            row.sources = list(sources)
            row.fetched = fetched
            row.created = created
            row.updated = updated
            row.unchanged = unchanged
            row.deactivated = deactivated
            row.errors = [
                {"source": error.source, "external_id": error.external_id, "error": error.error}
                for error in errors
            ]
            row.finished_at = finished_at
            session.flush()
            return _run(row)

    def stored_offers(self, match_keys: Sequence[str] | None = None) -> tuple[StoredOffer, ...]:
        query = select(OfferRow).order_by(OfferRow.id)
        if match_keys is not None:
            query = query.where(OfferRow.match_key.in_(set(match_keys)))
        with self._read() as session:
            return tuple(_stored(row) for row in session.scalars(query))

    def active_profile(self) -> StoredProfile | None:
        with self._read() as session:
            row = session.scalar(select(ProfileRow).where(ProfileRow.is_active.is_(True)))
            if row is None:
                return None
            return StoredProfile(id=row.id, profile=profile_from(row.criteria))

    def save_profile(self, profile: Profile, updated_at: datetime) -> StoredProfile:
        session = self._require()
        row = session.scalar(select(ProfileRow).where(ProfileRow.is_active.is_(True)))
        payload = profile_json(profile)
        if row is None:
            row = ProfileRow(
                name="default",
                is_active=True,
                criteria=payload,
                updated_at=updated_at,
            )
            session.add(row)
            session.flush()
        else:
            row.criteria = payload
            row.updated_at = updated_at
        return StoredProfile(id=row.id, profile=profile_from(row.criteria))

    def save_scores(
        self,
        profile_id: int,
        scored: Sequence[tuple[int, Score]],
        computed_at: datetime,
    ) -> None:
        if not scored:
            return
        session = self._require()
        rows = [
            {
                "offer_id": offer_id,
                "profile_id": profile_id,
                "score": result.total,
                "breakdown": [
                    {
                        "criterion": item.criterion,
                        "points": item.points,
                        "max": item.max,
                        "reason": item.reason,
                    }
                    for item in result.breakdown
                ],
                "scoring_version": result.version,
                "computed_at": computed_at,
            }
            for offer_id, result in scored
        ]
        for start in range(0, len(rows), 100):
            statement = insert(OfferScoreRow).values(rows[start : start + 100])
            session.execute(
                statement.on_conflict_do_update(
                    index_elements=["offer_id", "profile_id"],
                    set_={
                        "score": statement.excluded.score,
                        "breakdown": statement.excluded.breakdown,
                        "scoring_version": statement.excluded.scoring_version,
                        "computed_at": statement.excluded.computed_at,
                    },
                )
            )

    def has_outdated_scores(self, profile_id: int, version: str) -> bool:
        with self._read() as session:
            offer_ids = set(session.scalars(select(OfferRow.id)))
            if not offer_ids:
                return False
            current = set(
                session.scalars(
                    select(OfferScoreRow.offer_id).where(
                        OfferScoreRow.profile_id == profile_id,
                        OfferScoreRow.scoring_version == version,
                    )
                )
            )
            return offer_ids != current

    def search(self, criteria: SearchCriteria, profile_id: int, now: datetime) -> Page[GroupView]:
        with self._read() as session:
            return search_groups(session, criteria, profile_id, now)

    def set_state(
        self,
        offer_id: int,
        status: OfferStatus,
        note: str | None,
        updated_at: datetime,
    ) -> bool:
        session = self._require()
        offer = session.get(OfferRow, offer_id)
        if offer is None:
            return False
        row = session.get(UserOfferStateRow, offer_id)
        if row is None:
            session.add(
                UserOfferStateRow(
                    offer_id=offer_id,
                    status=status.value,
                    note=note,
                    updated_at=updated_at,
                )
            )
        else:
            row.status = status.value
            row.note = note
            row.updated_at = updated_at
        return True

    def get(self, offer_id: int, profile_id: int, now: datetime) -> OfferView | None:
        with self._read() as session:
            row = session.get(OfferRow, offer_id)
            if row is None:
                return None
            score_row = session.scalar(
                select(OfferScoreRow).where(
                    OfferScoreRow.offer_id == offer_id,
                    OfferScoreRow.profile_id == profile_id,
                )
            )
            members = list(
                session.scalars(
                    select(OfferRow)
                    .where(OfferRow.group_key == row.group_key)
                    .order_by(OfferRow.id)
                )
            )
            states = list(
                session.scalars(
                    select(UserOfferStateRow).where(
                        UserOfferStateRow.offer_id.in_([member.id for member in members])
                    )
                )
            )
            latest = max(states, key=lambda item: (item.updated_at, item.offer_id), default=None)
            duplicates = tuple(
                DuplicateRef(id=member.id, source=member.source, url=member.url or "")
                for member in members
                if member.id != row.id
            )
            score = (
                Score(0, "1", ())
                if score_row is None
                else Score(
                    total=score_row.score,
                    version=score_row.scoring_version,
                    breakdown=tuple(
                        CriterionScore(
                            criterion=str(item["criterion"]),
                            points=float(item["points"]),
                            max=int(item["max"]),
                            reason=str(item["reason"]),
                        )
                        for item in score_row.breakdown
                    ),
                )
            )
            return OfferView(
                id=row.id,
                offer=row_to_offer(row),
                score=score,
                status=None if latest is None else OfferStatus(latest.status),
                note=None if latest is None else latest.note,
                group_key=row.group_key,
                live=any(is_live(member.is_active, member.expires_at, now) for member in members),
                first_seen_at=row.first_seen_at,
                last_seen_at=row.last_seen_at,
                duplicates=duplicates,
            )

    def clear_state(self, offer_id: int) -> bool:
        session = self._require()
        row = session.get(OfferRow, offer_id)
        if row is None:
            return False
        member_ids = list(
            session.scalars(select(OfferRow.id).where(OfferRow.group_key == row.group_key))
        )
        states = session.scalars(
            select(UserOfferStateRow).where(UserOfferStateRow.offer_id.in_(member_ids))
        )
        for state in states:
            session.delete(state)
        return True

    def sync_runs(self, page: int, page_size: int) -> Page[SyncRun]:
        with self._read() as session:
            total = session.scalar(select(func.count()).select_from(SyncRunRow)) or 0
            rows = session.scalars(
                select(SyncRunRow)
                .order_by(SyncRunRow.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            return Page(
                items=tuple(_run(row) for row in rows),
                total=total,
                page=page,
                page_size=page_size,
            )

    def sync_run(self, run_id: int) -> SyncRun | None:
        with self._read() as session:
            row = session.get(SyncRunRow, run_id)
            if row is None:
                return None
            return _run(row)

    def rekey(self) -> int:
        session = self._require()
        rows = list(session.scalars(select(OfferRow)))
        for row in rows:
            values = offer_values(row_to_offer(row), row.last_seen_at, row.expires_at)
            row.company_norm = str(values["company_norm"])
            row.title_norm = str(values["title_norm"])
            row.search_text = str(values["search_text"])
            row.match_key = str(values["match_key"])
        self.regroup([row.match_key for row in rows])
        return len(rows)

    @contextmanager
    def _read(self) -> Iterator[Session]:
        if self._session is not None:
            yield self._session
            return
        with Session(self._engine) as session:
            yield session

    def _require(self) -> Session:
        if self._session is None:
            raise RuntimeError("repository changes require a transaction")
        return self._session


def _stored(row: OfferRow) -> StoredOffer:
    return StoredOffer(
        id=row.id,
        offer=row_to_offer(row),
        match_key=row.match_key,
        group_key=row.group_key,
        is_active=row.is_active,
        last_seen_at=row.last_seen_at,
        expires_at=row.expires_at,
    )


def _run(row: SyncRunRow) -> SyncRun:
    errors = row.errors or []
    sources = row.sources or []
    return SyncRun(
        id=row.id,
        provider=row.provider,
        sources=tuple(str(source) for source in sources),
        status=RunStatus(row.status),
        fetched=row.fetched or 0,
        created=row.created or 0,
        updated=row.updated or 0,
        unchanged=row.unchanged or 0,
        deactivated=row.deactivated or 0,
        errors=tuple(
            RecordFailure(item.get("source"), item.get("external_id"), str(item["error"]))
            for item in errors
        ),
        started_at=row.started_at,
        finished_at=row.finished_at,
    )
