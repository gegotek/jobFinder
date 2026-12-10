# 02 — Architecture

## Style

Modular monolith with a pragmatic hexagonal core ([ADR-0001](adr/0001-modular-monolith-pragmatic-hexagonal.md)). One deployable backend, one SPA frontend, one SQLite file. Ports exist only where there is I/O or real variation; everything else is plain Python.

```mermaid
flowchart LR
    subgraph Sources
        MOCK[Fixtures]
        JSON[JSON file<br/>incl. JJIT MCP export]
        MAIL[E-mail alerts<br/>later]
    end
    subgraph Backend["backend/app"]
        direction TB
        INFRA_P[infrastructure/providers]
        APP[application<br/>use cases + ports]
        DOM[domain<br/>JobOffer · fingerprint · score]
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

## Layers and dependency rule

| Layer | Contents | May import |
|---|---|---|
| `domain/` | `JobOffer`, `Salary`, `Skill`, `Profile`, enums, `normalize_*` helpers, `fingerprint()`, `score()` | standard library only |
| `application/` | Use cases (`SyncOffers`, `SearchOffers`, `UpdateOfferState`, `UpdateProfile`, `RescoreAll`) and `ports.py` | `domain` |
| `infrastructure/` | `providers/` (mock, json_file, later jjit_email), `database/` (SQLAlchemy models, repositories, Alembic), `llm/` (later) | `application`, `domain`, third-party libs |
| `api/` | FastAPI routers, Pydantic request/response DTOs, problem+json error handler | `application`, `domain` |
| `main.py`, `cli.py` | Composition root: reads settings, builds adapters, injects them into use cases | everything |

`import-linter` contracts in CI enforce: `domain` imports no other layer; `application` imports no `infrastructure` or `api`.

## Ports

```python
# application/ports.py
class JobProvider(Protocol):
    source: str
    def fetch(self) -> Iterable[RawOffer]: ...
    def normalize(self, raw: RawOffer) -> JobOffer: ...

class OfferRepository(Protocol):
    def upsert(self, offer: JobOffer) -> UpsertResult: ...      # created | updated | unchanged
    def find_canonical(self, fingerprint: str) -> OfferId | None: ...
    def search(self, criteria: SearchCriteria) -> Page[OfferView]: ...
    def get(self, offer_id: OfferId) -> OfferView | None: ...
    def save_scores(self, scores: Iterable[OfferScore]) -> None: ...
    def set_state(self, offer_id: OfferId, state: OfferState) -> None: ...
    # profile + sync_run persistence live here too until it hurts (YAGNI)

class Clock(Protocol):
    def now(self) -> datetime: ...

class OfferAnalyzer(Protocol):          # M7, optional
    def analyze(self, offer: JobOffer, profile: Profile) -> Analysis: ...
```

`RawOffer` is `Mapping[str, Any]` plus `external_id`. Providers are registered in a plain dict in `main.py`; there is no plugin system.

## Key flows

**Sync** (`POST /sync` or `jobfinder sync`):

```
provider.fetch()
  → for each raw: provider.normalize(raw)           # pure, tested on fixtures
  → offer.fingerprint = fingerprint(offer)          # domain
  → repo.upsert(offer)  by (source, external_id)    # created / updated
  → canonical_id = repo.find_canonical(fingerprint) # dedup across sources
  → score(offer, active_profile) → repo.save_scores
  → offers from this source not seen in this run → is_active = false
  → SyncRun saved with counts and per-offer errors (one bad record never aborts the run)
```

**Profile update** saves the profile, then `RescoreAll` recomputes `offer_scores` for active offers in one transaction.

**Search** is a single SQL query over `offers` joined with `offer_scores` and `user_offer_state`; by default it returns canonical offers only and excludes `hidden`.

## Scoring model

`score(offer, profile) -> ScoreResult(total: int 0–100, breakdown: list[CriterionScore], version: str)`. Each criterion yields a fraction 0..1 multiplied by its weight; weights live in the profile and default to technology 35, role + seniority 25, salary 20, work mode 15, location 5 ([ADR-0006](adr/0006-deterministic-scoring.md)).

| Criterion | Fraction rule (v1) |
|---|---|
| technology | 0.7 × share of profile `required_skills` present in offer + 0.3 × share of `nice_skills`; an offer-required skill on the profile's `avoid_skills` list caps it at 0 |
| role + seniority | 1.0 if seniority in profile list and title matches a `target_roles` keyword; 0.6 for one of the two; 0 otherwise |
| salary | missing salary → 0.5 (neutral); max ≥ profile minimum → 1.0; otherwise linear down to 0 at 70% of the minimum; uses the profile's preferred contract type |
| work mode | remote → 1.0 if `remote_ok`; hybrid → 0.6 if a location matches; on-site → 1.0 if a location matches, else 0 |
| location | 1.0 if any offer city is in profile locations or the offer is remote; else 0 |

Exclusions (company, title keyword) short-circuit to `total = 0` with reason `excluded`. The rules are versioned: changing any rule bumps `SCORING_VERSION`, and startup re-scores rows with an older version.

## Configuration

`pydantic-settings` reading env / `.env`: `JOBFINDER_DB_URL` (default `sqlite:///./data/jobfinder.db`), `JOBFINDER_IMPORT_DIR`, `JOBFINDER_LLM_ENABLED=false`, `ANTHROPIC_API_KEY` (M7 only).

## Frontend

Vite + React + TypeScript + Tailwind, TanStack Query for server state, filters held in URL search params (shareable, back-button friendly), API types generated from `openapi.json` with `openapi-typescript` ([ADR-0008](adr/0008-frontend-stack.md)). Pages: Offers (list + filters), Offer detail (drawer), Saved, Profile, Sync.

## Deployment

`docker-compose.yml` with `backend` (uvicorn) and `frontend` (Vite dev server; nginx static build later). The SQLite file sits on a named volume. Bound to `127.0.0.1`.
