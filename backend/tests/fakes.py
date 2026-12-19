from datetime import UTC, datetime, timedelta

from app.application.ports import FetchedBatch, RawOffer, RecordError
from app.domain.offer import JobOffer


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta


class FakeProvider:
    name = "fake"

    def __init__(self, offers: tuple[JobOffer, ...], snapshot: bool = True) -> None:
        self.offers = offers
        self._snapshot = snapshot
        self.prefix: tuple[RawOffer, ...] = ()
        self.failures: dict[tuple[str, str], str] = {}
        self.fetch_error: Exception | None = None

    def fetch(self) -> FetchedBatch:
        if self.fetch_error is not None:
            raise self.fetch_error
        built = tuple(RawOffer(offer.source, offer.external_id, offer.raw) for offer in self.offers)
        return FetchedBatch(snapshot=self._snapshot, offers=self.prefix + built)

    def normalize(self, raw: RawOffer) -> JobOffer:
        identity = (raw.source, raw.external_id)
        if identity in self.failures:
            raise RecordError(self.failures[identity])
        for offer in self.offers:
            if offer.source == raw.source and offer.external_id == raw.external_id:
                return offer
        raise RecordError("unknown offer")


NOW = datetime(2026, 12, 18, 12, tzinfo=UTC)
