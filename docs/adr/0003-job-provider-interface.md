# ADR-0003: Job provider interface with separate fetch and normalize

- Status: accepted
- Date: 2026-12-10

## Context

Sources differ in transport (fixtures, files, e-mail, maybe an API) and in record shape. The original sketch was `async fetch_jobs(filters) -> list[JobOffer]`, which fuses transport and mapping: mapping bugs then require the transport (network, mailbox) to reproduce, and data must be re-fetched after any mapping fix.

## Decision

```python
class JobProvider(Protocol):
    source: str
    def fetch(self) -> Iterable[RawOffer]: ...
    def normalize(self, raw: RawOffer) -> JobOffer: ...
```

- `fetch` does I/O only and yields raw records with their `external_id`.
- `normalize` is pure and is tested against committed fixtures (golden tests).
- The raw record is stored in `offers.raw`, so a mapping fix can re-normalize stored data without fetching again (`jobfinder renormalize --source X`).
- Synchronous by default; a provider that needs async HTTP wraps it internally. The sync use case is the only caller.
- No source-side filters in the port for now: personal-scale sources are small, and filtering happens in our database. If a source requires server-side filtering, add an optional `fetch(query)` parameter then.
- Providers are registered in a dict in `main.py`.

## Adding a source (checklist)

1. ADR confirming the source is permitted ([ADR-0004](0004-data-source-policy.md)).
2. `infrastructure/providers/<source>.py` implementing the port.
3. Fixtures in `tests/fixtures/<source>/` + golden normalization tests.
4. Register in `main.py`; expose in `GET /providers`.

## Consequences

- Mapping is testable offline and cheap to fix.
- `raw` increases database size (roughly a few KB per offer); acceptable.
- Errors are per record: `normalize` raising for one record is logged in the sync run and does not abort the run.
