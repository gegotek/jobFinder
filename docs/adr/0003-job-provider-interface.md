# ADR-0003: Job provider interface with separate fetch and normalize

- Status: accepted, revised 2026-12-13 (design reviews: `snapshot` flag; provider name separated from offer source)
- Date: 2026-12-10

## Context

Sources differ in transport (fixtures, files, e-mail, maybe an API) and in record shape. The original sketch was `async fetch_jobs(filters) -> list[JobOffer]`, which fuses transport and mapping: mapping bugs then need the transport (network, mailbox) to reproduce, and data must be re-fetched after every mapping fix.

Two later findings shaped the port further:

- Some imports hold a source's full current state, others only a slice (one assisted search). Treating a slice as the full state would deactivate everything outside it.
- How offers arrive (the provider) is not where they were published (the source): the `json` provider imports offers from `jjit_mcp`, and one file can hold several sources.

## Decision

```python
class JobProvider(Protocol):
    name: str          # how offers arrive: "mock", "json", ...
    snapshot: bool     # True: each fetch returns the full current state of its sources
    def fetch(self) -> Iterable[RawOffer]: ...
    def normalize(self, raw: RawOffer) -> JobOffer: ...
```

- `fetch` does I/O only and yields raw records, each with its `source` and `external_id`.
- `normalize` is pure and is tested against committed fixtures (golden tests).
- The raw record is stored in `offers.raw`, so a mapping fix can re-normalize stored data without fetching again (`jobfinder renormalize --source X`).
- Only snapshot providers deactivate offers missing from a sync, for each source seen in that run. Partial providers never deactivate; their offers expire instead ([07 §3](../07-domain-rules.md#3-live-offers)). The `mock` provider is a snapshot; the `json` provider takes the flag from the file's optional `snapshot` field (default `false`).
- Synchronous by default; a provider that needs async HTTP wraps it internally.
- No source-side filters in the port: sources are small at personal scale and filtering happens in our database. Add an optional `fetch(query)` parameter only when a source requires it.
- Providers are registered in a dict in `main.py`.

## Adding a provider (checklist)

1. ADR confirming the source is permitted ([ADR-0004](0004-data-source-policy.md)).
2. `infrastructure/providers/<name>.py` implementing the port, with `snapshot` set honestly.
3. Fixtures in `tests/fixtures/<name>/` and golden normalization tests.
4. Register in `main.py`; it then appears in `GET /providers`.

## Consequences

- Mapping is testable offline and cheap to fix.
- `raw` adds a few KB per offer; acceptable.
- Errors are per record: a record that fails `normalize` is logged in the sync run and does not abort it.
- A wrong `snapshot` flag is costly (mass deactivation), so it defaults to `false`.
