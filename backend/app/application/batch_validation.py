from app.application.ports import JobProvider, RawOffer, RecordError, RecordFailure
from app.domain.offer import JobOffer


def validate_batch(
    provider: JobProvider, raw_offers: tuple[RawOffer, ...]
) -> tuple[list[JobOffer], list[RecordFailure]]:
    offers: list[JobOffer] = []
    errors: list[RecordFailure] = []
    seen: set[tuple[str, str]] = set()
    for index, raw in enumerate(raw_offers, start=1):
        try:
            offer = provider.normalize(raw)
        except RecordError as error:
            message = str(error)
            if raw.source is None or raw.external_id is None:
                message = f"record {index}: {message}"
            errors.append(RecordFailure(raw.source, raw.external_id, message))
            continue
        identity = (offer.source, offer.external_id)
        if identity in seen:
            errors.append(RecordFailure(offer.source, offer.external_id, "duplicate offer"))
            continue
        seen.add(identity)
        offers.append(offer)
    return offers, errors
