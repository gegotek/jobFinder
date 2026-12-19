# 03 — Data model

Domain entities and database tables. Read before touching the `JobOffer` model, a table or a migration. How fields are computed (normalization, keys, live status) is in [07-domain-rules.md](07-domain-rules.md).

## Domain entities (`backend/app/domain`)

```python
class Seniority(StrEnum):    INTERN, JUNIOR, MID, SENIOR, LEAD, PRINCIPAL, UNKNOWN
class WorkMode(StrEnum):     REMOTE, HYBRID, ONSITE, UNKNOWN
class ContractType(StrEnum): B2B, EMPLOYMENT, MANDATE, OTHER
class SkillLevel(StrEnum):   REQUIRED, NICE_TO_HAVE

@dataclass(frozen=True)
class Skill:
    name: str                                 # normalized, e.g. "c++", "kubernetes"
    level: SkillLevel

@dataclass(frozen=True)
class Salary:
    contract: ContractType
    min_pln_month: int | None
    max_pln_month: int | None
    gross: bool | None
    original_currency: str                    # e.g. "EUR"
    original_period: str                      # "hour" | "month" | "year"
    rate_to_pln: Decimal                      # 1 for PLN; the rate used for the conversion

@dataclass(frozen=True)
class JobOffer:
    source: str                               # where it was published: "jjit_mcp", "sample", ...
    external_id: str                          # id within the source
    url: str
    title: str
    company: str
    seniority: Seniority
    work_mode: WorkMode
    locations: tuple[str, ...]                # normalized city names
    skills: tuple[Skill, ...]
    salaries: tuple[Salary, ...]              # at most one per contract type
    published_at: datetime | None
    source_expires_at: datetime | None        # expiry published by the source; see 07 §3
    description: str | None
    raw: Mapping[str, Any]                    # source payload as received

@dataclass(frozen=True)
class Profile:
    required_skills: tuple[str, ...]
    nice_skills: tuple[str, ...]
    avoid_skills: tuple[str, ...]
    target_roles: tuple[str, ...]             # title keywords: "tech lead", "architect"
    seniority: tuple[Seniority, ...]
    min_salary_pln_month: int | None
    preferred_contract: ContractType          # B2B or EMPLOYMENT; see 07 §5 Salary
    remote_ok: bool
    locations: tuple[str, ...]
    excluded_companies: tuple[str, ...]
    excluded_keywords: tuple[str, ...]
    weights: Weights                          # technology, role_seniority, salary, work_mode, location
```

## Database (SQLite, SQLAlchemy 2.0, Alembic)

Why SQLite: [ADR-0002](adr/0002-sqlite-sqlalchemy.md). Datetime columns are stored in UTC with microseconds. The application writes only timezone-aware values and reads them back as UTC.

```mermaid
erDiagram
    offers ||--o{ offer_scores : ""
    profiles ||--o{ offer_scores : ""
    offers ||--o| user_offer_state : ""
    offers ||--o{ offer_analyses : "M7"
    sync_runs
```

### `offers`

One row per offer per source.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `source`, `external_id` | TEXT NOT NULL | `UNIQUE(source, external_id)` |
| `url` | TEXT | |
| `title`, `company` | TEXT NOT NULL | as published |
| `company_norm`, `title_norm` | TEXT NOT NULL | inputs of `match_key` |
| `search_text` | TEXT NOT NULL | matched by free-text search `q` |
| `seniority`, `work_mode` | TEXT NOT NULL | enum values |
| `locations` | JSON | `["warszawa", "krakow"]` |
| `skills` | JSON | `[{"name": "c++", "level": "required"}]` |
| `salaries` | JSON | full list incl. original currency, period, gross flag, `rate_to_pln` |
| `salary_b2b_max`, `salary_emp_max` | INTEGER NULL | PLN / month for filtering and sorting: the maximum, or the minimum when the entry has no maximum |
| `description` | TEXT NULL | |
| `published_at` | DATETIME NULL | UTC |
| `source_expires_at` | DATETIME NULL | expiry published by the source; input of `expires_at`, see [07 §3](07-domain-rules.md#3-live-offers) |
| `first_seen_at`, `last_seen_at` | DATETIME NOT NULL | UTC |
| `is_active` | BOOLEAN NOT NULL | cleared by a snapshot sync that no longer returns the offer |
| `expires_at` | DATETIME NULL | effective expiry, computed as in [07 §3](07-domain-rules.md#3-live-offers) |
| `match_key`, `group_key` | TEXT NOT NULL | deduplication keys |
| `raw` | JSON NOT NULL | for re-normalization without re-fetching |

Indexes: `match_key`, `group_key`, `published_at`.

### `profiles`

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `name` | TEXT | |
| `is_active` | BOOLEAN | exactly one active (partial unique index) |
| `criteria` | JSON | serialized `Profile` |
| `updated_at` | DATETIME | |

### `offer_scores`

| Column | Type | Notes |
|---|---|---|
| `offer_id`, `profile_id` | FK | primary key together |
| `score` | INTEGER 0–100 | index `(profile_id, score)` |
| `breakdown` | JSON | `[{"criterion": "technology", "points": 30.5, "max": 35, "reason": "..."}]` |
| `scoring_version` | TEXT | |
| `computed_at` | DATETIME | |

### `user_offer_state`

| Column | Type | Notes |
|---|---|---|
| `offer_id` | PK, FK | stored per row, so it survives regrouping |
| `status` | TEXT | `saved`, `applied`, `rejected`, `hidden` |
| `note` | TEXT NULL | |
| `updated_at` | DATETIME | the group shows its most recent state |

### `sync_runs`

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `provider` | TEXT | e.g. `json` |
| `sources` | JSON | sources seen in this run, e.g. `["jjit_mcp"]` |
| `started_at`, `finished_at` | DATETIME | |
| `status` | TEXT | `running`, `succeeded`, `failed` |
| `fetched`, `created`, `updated`, `unchanged`, `deactivated` | INTEGER | |
| `errors` | JSON | `[{"source": "...", "external_id": "...", "error": "..."}]`; source and external id are null when the record had neither |

### `offer_analyses` (M7, optional)

`offer_id`, `profile_id`, `model`, `prompt_version`, `result` JSON, `created_at`. Cache key: `(offer_id, profile_id, model, prompt_version)`.

## Migrations

Alembic from the first table. Every schema change is a migration; tests run all migrations on a fresh in-memory database, so the migration path itself is tested.
