# 02 — Architecture

How the system is split and how data flows through it. Read before adding a module, layer, port or dependency. Business rules (normalization, deduplication, scoring) are in [07-domain-rules.md](07-domain-rules.md).

## Style

Modular monolith with a pragmatic hexagonal core ([ADR-0001](adr/0001-modular-monolith-pragmatic-hexagonal.md)): one backend process, one SPA, one SQLite file. Ports exist only where there is I/O or real variation; everything else is plain Python.

```mermaid
flowchart LR
    subgraph Sources
        MOCK[Sample file]
        JSON[JSON import<br/>incl. JJIT MCP export]
        MAIL[E-mail alerts<br/>later]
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

    MOCK & JSON & MAIL --> INFRA_P --> APP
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
| `application/` | Use cases (`SyncOffers`, `SearchOffers`, `UpdateOfferState`, `UpdateProfile`, `RescoreAll`) and `ports.py` | `domain` |
| `infrastructure/` | `providers/` (mock, json_file, later jjit_email), `database/` (SQLAlchemy models, repository, Alembic), `llm/` (M7) | `application`, `domain`, third-party libraries |
| `api/` | FastAPI routers, Pydantic DTOs, problem+json error handler, host check | `application`, `domain` |
| `main.py`, `cli.py` | Composition root: read settings, build adapters, inject them into use cases | everything |

`import-linter` enforces in CI: `domain` imports no other layer; `application` imports neither `infrastructure` nor `api`; neither of them imports `main` or `settings`. `tests/test_architecture.py` checks that `domain` imports only the standard library.

## Ports

```python
# application/ports.py
class JobProvider(Protocol):
    name: str             # provider name: "mock", "json", ...
    snapshot: bool        # True: each fetch returns the full current state of its sources
    def fetch(self) -> Iterable[RawOffer]: ...
    def normalize(self, raw: RawOffer) -> JobOffer: ...

class OfferRepository(Protocol):
    def upsert(self, offer: JobOffer) -> UpsertResult: ...       # created | updated | unchanged, + previous match_key
    def regroup(self, match_keys: Iterable[str]) -> None: ...   # recompute group_key
    def deactivate_missing(self, sources: set[str], seen: set[tuple[str, str]]) -> int: ...
    def search(self, criteria: SearchCriteria) -> Page[GroupView]: ...
    def get(self, offer_id: OfferId) -> OfferView | None: ...
    def save_scores(self, scores: Iterable[OfferScore]) -> None: ...
    def set_state(self, offer_id: OfferId, state: OfferState) -> None: ...
    # profile and sync-run persistence live here too until that hurts (YAGNI)

class Clock(Protocol):
    def now(self) -> datetime: ...

class OfferAnalyzer(Protocol):          # M7, optional
    def analyze(self, offer: JobOffer, profile: Profile) -> Analysis: ...
```

A **provider** is how offers arrive; a **source** is where they were published. They differ: the `json` provider can import offers from the `jjit_mcp` source, and one file can hold several sources. Every `RawOffer` carries its `source` and `external_id`. Providers are registered in a plain dict in `main.py`.

## Flows

### Sync (`POST /sync` or `jobfinder sync`)

```
provider.fetch()
  → for each raw: provider.normalize(raw)          # pure, tested on fixtures
  → match_key(offer)                               # domain
  → repo.upsert(offer) by (source, external_id)    # sets last_seen_at, expires_at; returns previous match_key
  → repo.regroup(touched match_keys)               # new keys and changed old keys, see 07 §2
  → score(offer, active profile) → repo.save_scores
  → if provider.snapshot: repo.deactivate_missing(sources seen in this run, ids seen)
  → save SyncRun with counts and per-record errors
```

One bad record is logged in the sync run and never aborts it. A partial import never deactivates anything, so two assisted searches with different filters do not erase each other ([07 §3](07-domain-rules.md#3-live-offers)).

### Search (`GET /offers`)

One SQL query over `offers`, `offer_scores` and `user_offer_state`: row filters, then group fields and one representative per `group_key` via a window function, then group filters, sorting and paging. Semantics: [07 §4](07-domain-rules.md#4-groups-in-search).

### Profile update (`PUT /profile`)

Save the profile, then `RescoreAll` recomputes `offer_scores` for all offers in one transaction.

## Configuration

`pydantic-settings`, read from the environment or from `.env` in the repository root; the environment wins. Relative paths start at the repository root. In Docker Compose, `docker-compose.yml` lists each setting the backend container receives from the shell or `.env`, so a new setting needs a line there too. The three path settings are fixed in that file, with `data/` mounted read-only.

| Setting | Default | Purpose |
|---|---|---|
| `JOBFINDER_DB_URL` | `sqlite:///./data/jobfinder.db` | database |
| `JOBFINDER_IMPORT_DIR` | `data/imports` | the only folder the `json` provider reads from (git-ignored) |
| `JOBFINDER_SAMPLE_FILE` | `data/sample_jobs.json` | file read by the `mock` provider |
| `JOBFINDER_OFFER_TTL_DAYS` | `30` | expiry of offers from partial sources |
| `JOBFINDER_ALLOWED_HOSTS` | `localhost,127.0.0.1` | `Host` header values the API accepts |
| `JOBFINDER_LLM_ENABLED` | `false` | M7 |
| `ANTHROPIC_API_KEY` | none | M7 only |

## Frontend

Vite + React + TypeScript + Tailwind; TanStack Query for server state; filters in URL search params; API types generated from `openapi.json` with `openapi-typescript` ([ADR-0008](adr/0008-frontend-stack.md)). Pages: Offers (list + filters), Offer detail (drawer), Saved, Profile, Sync.

## Deployment and local security

`docker-compose.yml` runs `backend` (uvicorn) and `frontend` (Vite dev server; static nginx build later). The SQLite file sits on a named volume.

The API has no authentication, so two measures keep it private:

- **Ports**: inside a container the server listens on `0.0.0.0`, so every published port is mapped as `"127.0.0.1:<port>:<port>"`. A bare `"<port>:<port>"` exposes the API to the whole local network.
- **Host check**: `TrustedHostMiddleware` accepts only `JOBFINDER_ALLOWED_HOSTS`. This blocks DNS rebinding, where a website you visit points its own domain at `127.0.0.1` to read your API. A container-to-container call by service name (e.g. the Vite proxy calling `backend:8000`) must either keep the browser's `Host` header (proxy `changeOrigin: false`) or add the service name to the list.
