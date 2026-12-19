from datetime import datetime, timedelta
from typing import TypedDict

from app.application.ports import (
    Clock,
    ImportFileError,
    JobProvider,
    OfferRepository,
    RawOffer,
    RecordError,
    RecordFailure,
    RunStatus,
    SyncRun,
    UpsertOutcome,
)
from app.domain.lifecycle import effective_expiry
from app.domain.offer import JobOffer
from app.domain.profile import DEFAULT_PROFILE, normalized_profile
from app.domain.scoring import score


class _Stored(TypedDict):
    sources: tuple[str, ...]
    fetched: int
    created: int
    updated: int
    unchanged: int
    deactivated: int
    errors: tuple[RecordFailure, ...]


class SyncOffers:
    def __init__(
        self,
        provider: JobProvider,
        repository: OfferRepository,
        clock: Clock,
        ttl_days: int,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._clock = clock
        self._ttl_days = ttl_days

    def run(self) -> SyncRun:
        started = self._clock.now()
        run_id = self._repository.start_run(self._provider.name, started)
        try:
            batch = self._provider.fetch()
            prepared, errors = self._validate(batch.offers)
            if errors:
                return self._failed(run_id, fetched=len(batch.offers), errors=tuple(errors))
            with self._repository.transaction():
                outcome = self._store(prepared, batch.snapshot, started)
        except ImportFileError as error:
            return self._failed(
                run_id,
                fetched=0,
                errors=(RecordFailure(None, None, str(error)),),
            )
        except Exception as error:
            self._failed(run_id, fetched=0, errors=(RecordFailure(None, None, str(error)),))
            raise
        return self._repository.finish_run(
            run_id,
            status=RunStatus.SUCCEEDED,
            finished_at=self._clock.now(),
            **outcome,
        )

    def _failed(self, run_id: int, *, fetched: int, errors: tuple[RecordFailure, ...]) -> SyncRun:
        return self._repository.finish_run(
            run_id,
            status=RunStatus.FAILED,
            sources=(),
            fetched=fetched,
            created=0,
            updated=0,
            unchanged=0,
            deactivated=0,
            errors=errors,
            finished_at=self._clock.now(),
        )

    def _validate(
        self, raw_offers: tuple[RawOffer, ...]
    ) -> tuple[list[JobOffer], list[RecordFailure]]:
        offers: list[JobOffer] = []
        errors: list[RecordFailure] = []
        seen: set[tuple[str, str]] = set()
        for raw in raw_offers:
            if raw.source is None or raw.external_id is None:
                errors.append(
                    RecordFailure(
                        raw.source,
                        raw.external_id,
                        "offer needs a source and external_id",
                    )
                )
                continue
            identity = (raw.source, raw.external_id)
            if identity in seen:
                errors.append(RecordFailure(raw.source, raw.external_id, "duplicate offer"))
                continue
            seen.add(identity)
            try:
                offers.append(self._provider.normalize(raw))
            except RecordError as error:
                errors.append(RecordFailure(raw.source, raw.external_id, str(error)))
        return offers, errors

    def _store(self, offers: list[JobOffer], snapshot: bool, seen_at: datetime) -> _Stored:
        counts = {UpsertOutcome.CREATED: 0, UpsertOutcome.UPDATED: 0, UpsertOutcome.UNCHANGED: 0}
        match_keys: list[str] = []
        accepted: list[tuple[int, JobOffer]] = []
        sources: set[str] = set()
        seen: set[tuple[str, str]] = set()
        for offer in offers:
            ttl = None if snapshot else timedelta(days=self._ttl_days)
            expires_at = effective_expiry(offer.source_expires_at, seen_at, ttl)
            result = self._repository.upsert(offer, seen_at, expires_at)
            counts[result.outcome] += 1
            match_keys.append(result.match_key)
            if result.previous_match_key is not None:
                match_keys.append(result.previous_match_key)
            sources.add(offer.source)
            seen.add((offer.source, offer.external_id))
            accepted.append((result.offer_id, offer))
        self._repository.regroup(match_keys)
        profile = self._repository.active_profile()
        if profile is None:
            profile = self._repository.save_profile(normalized_profile(DEFAULT_PROFILE), seen_at)
        self._repository.save_scores(
            profile.id,
            [(offer_id, score(offer, profile.profile)) for offer_id, offer in accepted],
            seen_at,
        )
        deactivated = self._repository.deactivate_missing(sources, seen) if snapshot else 0
        return {
            "sources": tuple(sorted(sources)),
            "fetched": len(offers),
            "created": counts[UpsertOutcome.CREATED],
            "updated": counts[UpsertOutcome.UPDATED],
            "unchanged": counts[UpsertOutcome.UNCHANGED],
            "deactivated": deactivated,
            "errors": (),
        }
