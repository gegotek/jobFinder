from dataclasses import dataclass

from app.application.batch_validation import validate_batch
from app.application.ports import ImportFileError, JobProvider, RecordFailure


@dataclass(frozen=True)
class ImportCheck:
    fetched: int
    valid: int
    snapshot: bool
    sources: tuple[str, ...]
    errors: tuple[RecordFailure, ...]


def check_import(provider: JobProvider) -> ImportCheck:
    try:
        batch = provider.fetch()
    except ImportFileError as error:
        return ImportCheck(
            fetched=0,
            valid=0,
            snapshot=False,
            sources=(),
            errors=(RecordFailure(None, None, str(error)),),
        )
    offers, errors = validate_batch(provider, batch.offers)
    sources = {raw.source for raw in batch.offers if raw.source is not None}
    return ImportCheck(
        fetched=len(batch.offers),
        valid=len(offers),
        snapshot=batch.snapshot,
        sources=tuple(sorted(sources)),
        errors=tuple(errors),
    )
