# 06 — Testing strategy

How the code is tested and which cases must exist. Read before writing tests or test doubles.

## Principles

- Test-first (`tdd` skill): write a red test for a behaviour, make it green, refactor.
- Test behaviour through public interfaces (use cases, endpoints, domain functions), not private helpers.
- Prefer **fakes** (working in-memory implementations of ports) over mock objects; reserve mocks for asserting that an interaction happened.
- The suite runs offline: `pytest-socket` blocks network by default; no LLM key needed.
- Determinism: inject `Clock`; no `datetime.now()` or randomness in domain or application code.

## Layers

| Layer | Tool | What | Speed |
|---|---|---|---|
| Domain unit | pytest + hypothesis | every rule in [07-domain-rules.md](07-domain-rules.md); property tests for the deduplication invariants | ms |
| Provider golden | pytest | `normalize()` of each fixture in `tests/fixtures/<provider>/` vs a committed expected JSON | ms |
| Use case | pytest | `SyncOffers`, `SearchOffers`, `UpdateProfile` with `FakeProvider`, `FixedClock` and the real `SqlAlchemyOfferRepository` on in-memory SQLite (migrations applied) | 10s of ms |
| API | pytest + `httpx`/`TestClient` | status codes, schemas, problem+json, query parsing; app wired with a real SQLite in-memory DB | 10s of ms |
| Contract drift | pytest | generated `openapi.json` equals the committed one | ms |
| Architecture | import-linter, pytest | layer dependency rule; `domain` imports only the standard library | ms |
| Frontend component | vitest + Testing Library + MSW | filters ↔ URL, list rendering, state change, profile form validation | ms |
| E2E (M6) | Playwright | import sample → list → open detail → save | seconds |

## Test doubles (in `backend/tests/fakes.py`)

| Port | Fake |
|---|---|
| `JobProvider` | `FakeProvider(offers, snapshot=…)`; `fetch()` returns the snapshot flag with the raw records. The `mock` provider itself is production code over the sample file |
| `OfferRepository` | none: the real repository on in-memory SQLite is fast enough, and a hand-written fake would duplicate every search filter in Python |
| `Clock` | `FixedClock(datetime)` with `advance()` |
| `OfferAnalyzer` | `FakeAnalyzer(result)`; production default is `NullAnalyzer` |

## Key cases

Domain rules (M1): one test per rule in [07-domain-rules.md](07-domain-rules.md), plus the acceptance examples in [01-requirements.md](01-requirements.md#acceptance-examples).

Integration cases that must exist by the end of M3:

**Sync**
- Identical re-import: 0 created, all unchanged.
- Snapshot provider: an offer missing from a later sync becomes inactive, for each source seen in that run; sources not in the run are untouched.
- Partial provider: a later import with different offers deactivates nothing; an offer unseen for `JOBFINDER_OFFER_TTL_DAYS` stops being live (driven by `FixedClock.advance()`).
- One file holding two sources: offers are stored under their own sources; the sync run lists both.
- An offer changes its title, so its `match_key` changes: the old key is regrouped too, and an unknown-seniority offer left under it no longer inherits the moved offer's seniority.
- One malformed record: run `failed`, nothing stored, every error listed. After the file is fixed, the import succeeds.

**Search and groups**
- Group score is the highest score among passing live rows; sorting by score uses it. A live row scoring 40 and a dead row scoring 90 give the group 40, represented by the live row.
- A row filter (e.g. `source`) that only one row of a group passes still returns the group, represented by that row.
- `status` filter uses the group state, even when the state was set on a non-representative row.
- Representative goes inactive while a duplicate stays live: the group is still listed, represented by the live row.
- `q=senior` finds "Senior C++ Software Engineer" (free text uses `search_text`, not `title_norm`).

**API and security**
- `PUT /profile` re-scores; `PUT /offers/{id}/state` is idempotent; hidden groups are excluded by default.
- `POST /sync` with a `file` path escaping the import dir → 400.
- A request with `Host: evil.example` → 400.

## Fixtures

- `backend/tests/fixtures/<provider>/*.json`: raw payloads and expected normalization results. The [synthetic JJIT export](../backend/tests/fixtures/jjit_mcp/) follows the shape documented in [spike S1](spikes/S1-jjit-mcp-output.md). Real offers stay local ([ADR-0004](adr/0004-data-source-policy.md)).
- `data/sample_jobs.json`: fictional offers read by the `mock` provider; each offer's `description` says which rule it exercises.

## Coverage

Reported in CI; targets domain ≥ 90%, overall ≥ 80%. From M3, CI fails below those targets.
