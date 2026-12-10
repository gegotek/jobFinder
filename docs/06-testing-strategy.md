# 06 — Testing strategy

## Principles

- Test-first (`tdd` skill): write a red test for a behaviour, make it green, refactor.
- Test behaviour through public interfaces (use cases, endpoints, domain functions), not private helpers.
- Prefer **fakes** (working in-memory implementations of ports) over mock objects; reserve mocks for asserting that an interaction happened.
- The suite runs offline: `pytest-socket` blocks network by default; no LLM key needed.
- Determinism: inject `Clock`; no `datetime.now()` or randomness in domain or application code.

## Layers

| Layer | Tool | What | Speed |
|---|---|---|---|
| Domain unit | pytest + hypothesis | normalization, fingerprint invariants, every scoring rule and exclusion | ms |
| Provider golden | pytest | `normalize()` of each fixture in `tests/fixtures/<source>/` vs a committed expected JSON | ms |
| Use case | pytest + fakes | `SyncOffers`, `SearchOffers`, `UpdateProfile` with `FakeProvider`, `InMemoryOfferRepository`, `FixedClock` | ms |
| Repository contract | pytest, parametrized | one suite run against both `InMemoryOfferRepository` and `SqlAlchemyOfferRepository` (in-memory SQLite, migrations applied) | 10s of ms |
| API | pytest + `httpx`/`TestClient` | status codes, schemas, problem+json, query parsing; app wired with a real SQLite in-memory DB | 10s of ms |
| Contract drift | pytest | generated `openapi.json` equals the committed one | ms |
| Architecture | import-linter | layer dependency rule | ms |
| Frontend component | vitest + Testing Library + MSW | filters ↔ URL, list rendering, state change, profile form validation | ms |
| E2E (M6) | Playwright | import sample → list → open detail → save | seconds |

## Test doubles (in `backend/tests/fakes.py`)

| Port | Fake |
|---|---|
| `JobProvider` | `FakeProvider(raw_offers, normalize=…)`; also `MockProvider` itself, which is production code over fixtures |
| `OfferRepository` | `InMemoryOfferRepository` (kept honest by the shared contract suite) |
| `Clock` | `FixedClock(datetime)` with `advance()` |
| `OfferAnalyzer` | `FakeAnalyzer(result)`; production default is `NullAnalyzer` |

## Key cases (must exist by end of M3)

- Re-import of the same file: 0 created, N updated or unchanged.
- Same job from two sources: one canonical, one duplicate; list shows one.
- Offer disappears from a later sync of its source: `is_active = false`; other sources untouched.
- One malformed record: run `succeeded`, error recorded, other records stored.
- Fingerprint ignores case, diacritics, legal suffix, gender tags, location order.
- Score: excluded company → 0; missing salary → neutral; weights changed → totals change, breakdown sums to total.
- `PUT /profile` re-scores; `PUT /offers/{id}/state` is idempotent; hidden offers excluded by default.
- `POST /sync` with a path escaping the import dir → 400.

## Fixtures

- `tests/fixtures/<source>/*.json`: raw payloads; for real sources, captured once and stripped of personal data.
- `data/sample_jobs.json`: fictional offers used by the mock provider and for manual demos; covers a duplicate across sources and an excluded company.

## Coverage

Reported in CI; targets domain ≥ 90%, overall ≥ 80%. A target is a signal, not a gate, until M3; after that, CI fails below it.
