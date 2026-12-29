# 02 — Architecture

How the system is split and how data flows through it. Read before adding a module, layer, port or dependency. Business rules (normalization, deduplication, scoring) are in [07-domain-rules.md](07-domain-rules.md).

## Style

Modular monolith with a pragmatic hexagonal core ([ADR-0001](adr/0001-modular-monolith-pragmatic-hexagonal.md)): one backend process, one SPA, one SQLite file. Ports exist only where there is I/O or real variation; everything else is plain Python.

```mermaid
flowchart LR
    subgraph Sources
        MOCK[Sample file]
        JSON[JSON import<br/>incl. JJIT MCP export]
    end
    subgraph Backend["backend/app"]
        direction TB
        INFRA_P[infrastructure/providers]
        APP[application<br/>use cases + ports]
        DOM[domain<br/>rules from 07]
        INFRA_DB[infrastructure/database]
        API[api<br/>FastAPI routers + DTOs]
        CLI[cli.py]
    end
    DB[(SQLite)]
    FE[frontend<br/>React + TS + Tailwind]

    MOCK & JSON --> INFRA_P --> APP
    APP --> DOM
    APP --> INFRA_DB --> DB
    API --> APP
    CLI --> APP
    FE -- REST /api/v1 --> API
```

## Layers

| Layer | Contents | May import |
|---|---|---|
| `domain/` | Entities (`JobOffer`, `Salary`, `Skill`, `Profile`), enums, normalization helpers, `match_key()`, `group_seniority()`, `score()` | standard library only |
| `application/` | Use cases (`SyncOffers`, `check_import`, `SearchOffers`, `GetProfile`, `UpdateProfile`, `RescoreAll`) and `ports.py` | `domain` |
| `infrastructure/` | `providers/` (mock, json), `database/` (SQLAlchemy models, repository, Alembic), `llm/` (M7) | `application`, `domain`, third-party libraries |
| `api/` | FastAPI routers, Pydantic DTOs, problem+json error handler, host check | `application`, `domain` |
| `main.py`, `cli.py`, `composition.py` | Composition root: `composition.py` reads settings and builds adapters; `main.py` and `cli.py` call it | everything |

`import-linter` enforces in CI: `domain` imports no other layer; `application` imports neither `infrastructure` nor `api`; inner layers do not import `main`, `cli`, `composition` or `settings`. `tests/test_architecture.py` checks that `domain` imports only the standard library.

## Ports

```python
# application/ports.py
class JobProvider(Protocol):
    name: str             # provider name: "mock", "json", ...
    def fetch(self) -> FetchedBatch: ...   # snapshot flag plus raw records
    def normalize(self, raw: RawOffer) -> JobOffer: ...

class OfferRepository(Protocol):
    def transaction(self) -> AbstractContextManager[None]: ...
    def upsert(self, offer: JobOffer, seen_at: datetime, expires_at: datetime | None) -> UpsertResult: ...
    def regroup(self, match_keys: Sequence[str]) -> None: ...
    def deactivate_missing(self, sources: set[str], seen: set[tuple[str, str]]) -> int: ...
    def start_run(self, provider: str, started_at: datetime) -> int: ...
    def finish_run(self, run_id: int, *, status: RunStatus, sources: tuple[str, ...], fetched: int, created: int, updated: int, unchanged: int, deactivated: int, errors: tuple[RecordFailure, ...], finished_at: datetime) -> SyncRun: ...
    def stored_offers(self, match_keys: Sequence[str] | None = None) -> tuple[StoredOffer, ...]: ...
    def active_profile(self) -> StoredProfile | None: ...
    def save_profile(self, profile: Profile, updated_at: datetime) -> StoredProfile: ...
    def save_scores(self, profile_id: int, scored: Sequence[tuple[int, Score]], computed_at: datetime) -> None: ...
    def rekey(self) -> int: ...
    def search(self, criteria: SearchCriteria, profile_id: int, now: datetime) -> Page[GroupView]: ...
    def has_outdated_scores(self, profile_id: int, version: str) -> bool: ...
    def set_state(self, offer_id: int, status: OfferStatus, note: str | None, updated_at: datetime) -> bool: ...
    def get(self, offer_id: int, profile_id: int, now: datetime) -> OfferView | None: ...
    def clear_state(self, offer_id: int) -> bool: ...
    def sync_runs(self, page: int, page_size: int) -> Page[SyncRun]: ...
    def sync_run(self, run_id: int) -> SyncRun | None: ...

class Clock(Protocol):
    def now(self) -> datetime: ...

class OfferAnalyzer(Protocol):          # M7, optional
    def analyze(self, offer: JobOffer, profile: Profile) -> Analysis: ...
```

A **provider** is how offers arrive; a **source** is where they were published. They differ: the `json` provider can import offers from the `jjit_mcp` source, and one file can hold several sources. Every `RawOffer` carries its `source` and `external_id` when the record has them. `fetch` returns a `FetchedBatch` because a JSON file names `snapshot` only after it is read. The `mock` provider always reports a snapshot. Providers are built in `composition.py`.

## Flows

### Sync (`POST /sync` or `jobfinder sync`)

```
provider.fetch()                          # FetchedBatch: snapshot flag + raw records
  → normalize every record first           # any record error fails the run before a write
  → one transaction:
      effective_expiry, upsert, regroup, score, deactivate_missing for a snapshot
  → save SyncRun
```

A record error fails the whole run: the stored offers do not change, and the run lists every error. An unreadable file does the same with status `failed`. A partial import never deactivates anything, so two assisted searches with different filters do not erase each other ([07 §3](07-domain-rules.md#3-live-offers)). The first successful sync saves the default profile when none is stored and does not replace one that already exists.

At API startup, `main.py` calls `composition.open_services`: migrate, recompute outdated scores, then serve requests. Each request gets its own repository instance, because `SqlAlchemyOfferRepository` keeps its open session on the instance. Sync and profile update share one write lock so they cannot overlap ([ADR-0002](adr/0002-sqlite-sqlalchemy.md)).

### Import validation (`jobfinder validate`)

`check_import` uses the same JSON provider and batch validation as sync, but returns counts and errors to the CLI without opening the database or saving a sync run.

### Search (`GET /offers`)

One SQL query over `offers`, `offer_scores` and `user_offer_state`: row filters, then group fields and one representative per `group_key` via a window function, then group filters, sorting and paging. Semantics: [07 §4](07-domain-rules.md#4-groups-in-search).

### Profile update (`PUT /profile`)

Save the profile and recompute `offer_scores` for all offers in one transaction. The write lock serializes this with sync.

## Configuration

`pydantic-settings`, read from the environment or from `.env` in the repository root; the environment wins. Relative paths start at the repository root. In Docker Compose, `docker-compose.yml` lists each setting the backend container receives from the shell or `.env`, so a new setting needs a line there too. The three path settings are fixed in that file, with `data/` mounted read-only.

| Setting | Default | Purpose |
|---|---|---|
| `JOBFINDER_DB_URL` | `sqlite:///./data/jobfinder.db` | database |
| `JOBFINDER_IMPORT_DIR` | `data/imports` | the only folder the `json` provider reads from (git-ignored) |
| `JOBFINDER_SAMPLE_FILE` | `data/sample_jobs.json` | file read by the `mock` provider |
| `JOBFINDER_OFFER_TTL_DAYS` | `30` | expiry of offers from partial sources |
| `JOBFINDER_RATES_TO_PLN` | `{"EUR": "4.30", "USD": "3.70"}` | static currency rates recorded on each salary |
| `JOBFINDER_ALLOWED_HOSTS` | `localhost,127.0.0.1` | `Host` header values the API accepts |
| `JOBFINDER_LLM_ENABLED` | `false` | M7 |
| `ANTHROPIC_API_KEY` | none | M7 only |

## Frontend

Vite + React + TypeScript + Tailwind; TanStack Query for server state; filters in URL search params; API types generated from `openapi.json` with `openapi-typescript` ([ADR-0008](adr/0008-frontend-stack.md)). Client-side routing uses `react-router` ([ADR-0010](adr/0010-frontend-routing.md)). Pages: Offers (list + filters in the URL), Offer detail (drawer with breakdown, duplicates, status and note), Saved ([04](04-api-contract.md)), Profile (form; weight rules in [07 §5](07-domain-rules.md#5-scoring)), Sync (run an import and browse run history).

## Deployment and local security

`docker-compose.yml` runs `backend` (uvicorn) and `frontend` (Vite dev server; static nginx build later). The SQLite file sits on a named volume.

The API has no authentication, so two measures keep it private:

- **Ports**: inside a container the server listens on `0.0.0.0`, so every published port is mapped as `"127.0.0.1:<port>:<port>"`. A bare `"<port>:<port>"` exposes the API to the whole local network.
- **Host check**: `TrustedHostMiddleware` accepts only `JOBFINDER_ALLOWED_HOSTS`. This blocks DNS rebinding, where a website you visit points its own domain at `127.0.0.1` to read your API. A container-to-container call by service name (e.g. the Vite proxy calling `backend:8000`) must either keep the browser's `Host` header (proxy `changeOrigin: false`) or add the service name to the list.
