# ADR-0003: Job provider interface with separate fetch and normalize

- Status: accepted, revised 2026-12-18 (`snapshot` comes back from `fetch`; one bad record fails the whole run)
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
    def fetch(self) -> FetchedBatch: ...   # snapshot: bool, plus raw records
    def normalize(self, raw: RawOffer) -> JobOffer: ...
```

- `fetch` does I/O only and returns raw records, each with its `source` and `external_id` when the record has them, plus the `snapshot` flag learned while reading. A JSON file does not know that flag until it is open, so the flag is not an attribute of the provider.
- `normalize` is pure and is tested against committed fixtures (golden tests).
- The raw record is stored in `offers.raw`, so a mapping fix can re-normalize stored data without fetching again (`jobfinder renormalize --source X`).
- Only a fetch that reports `snapshot` deactivates offers missing from a sync, for each source seen in that run, and only after every record in the file has been accepted. Any record error fails the run before deactivation, so a bad file never changes what is stored. Partial fetches never deactivate; their offers expire instead ([07 §3](../07-domain-rules.md#3-live-offers)). The `mock` provider always reports a snapshot. The `json` provider reports the file's `snapshot` field (default `false`).
- `GET /providers` still lists `mock` as `snapshot: true` and `json` as `snapshot: false`. That is the provider default, not the flag of the last file.
- Synchronous by default; a provider that needs async HTTP wraps it internally.
- No source-side filters in the port: sources are small at personal scale and filtering happens in our database. Add an optional `fetch(query)` parameter only when a source requires it.
- Providers are built in `composition.py`, which `main.py` and `cli.py` call.

## Adding a provider (checklist)

1. ADR confirming the source is permitted ([ADR-0004](0004-data-source-policy.md)).
2. `infrastructure/providers/<name>.py` implementing the port, with `snapshot` reported honestly by `fetch`.
3. Fixtures in `tests/fixtures/<name>/` and golden normalization tests.
4. Register it in `composition.py`; it then appears in `GET /providers`.

## Consequences

- Mapping is testable offline and cheap to fix.
- `raw` adds a few KB per offer; acceptable.
- Errors are collected per record, but one bad record fails the whole run and nothing already stored is changed.
- A wrong `snapshot` flag is costly (mass deactivation), so it defaults to `false`.
