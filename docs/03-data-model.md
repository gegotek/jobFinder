# 03 — Data model

## Domain model (`backend/app/domain`)

```python
class Seniority(StrEnum):   INTERN, JUNIOR, MID, SENIOR, LEAD, PRINCIPAL, UNKNOWN
class WorkMode(StrEnum):    REMOTE, HYBRID, ONSITE, UNKNOWN
class ContractType(StrEnum): B2B, EMPLOYMENT, MANDATE, OTHER
class SkillLevel(StrEnum):  REQUIRED, NICE_TO_HAVE

@dataclass(frozen=True)
class Skill:        name: str; level: SkillLevel          # name canonicalized: "c++", "python", "k8s"→"kubernetes"

@dataclass(frozen=True)
class Salary:       contract: ContractType; min_pln_month: int | None; max_pln_month: int | None
                    original_currency: str; original_period: str   # "month" | "hour" | "year"

@dataclass(frozen=True)
class JobOffer:
    source: str; external_id: str; url: str
    title: str; company: str
    seniority: Seniority; work_mode: WorkMode
    locations: tuple[str, ...]                # canonical city names
    skills: tuple[Skill, ...]
    salaries: tuple[Salary, ...]              # one per contract type
    published_at: datetime | None
    description: str | None
    raw: Mapping[str, Any]

@dataclass(frozen=True)
class Profile:
    required_skills, nice_skills, avoid_skills: tuple[str, ...]
    target_roles: tuple[str, ...]             # title keywords: "tech lead", "architect"
    seniority: tuple[Seniority, ...]
    min_salary_pln_month: int | None; preferred_contract: ContractType
    remote_ok: bool; locations: tuple[str, ...]
    excluded_companies, excluded_keywords: tuple[str, ...]
    weights: Weights                          # technology 35, role 25, salary 20, work_mode 15, location 5
```

### Normalization rules

- **Salary**: hourly × 168, yearly ÷ 12; currencies converted to PLN with a static rate table in config (rates are a snapshot, recorded per offer, not live). Gross/net is kept as given and flagged in `raw`.
- **Seniority**: from the source field if present, else from title keywords (`junior`, `mid`/`regular`, `senior`, `lead`/`tech lead`/`staff`, `principal`/`architect`).
- **Skills**: lowercase, trimmed, alias table (`cpp`→`c++`, `golang`→`go`, `k8s`→`kubernetes`, `js`→`javascript`).
- **Locations**: city names with diacritics removed and aliased (`Warszawa`/`Warsaw` → `warszawa`).

## Fingerprint ([ADR-0005](adr/0005-deduplication.md))

```
fingerprint = sha1( FINGERPRINT_VERSION | company_norm | title_norm | sorted(locations) | seniority )
company_norm: lowercase, strip diacritics, strip legal suffixes (sp. z o.o., s.a., gmbh, ltd, inc), collapse whitespace
title_norm:   lowercase, strip diacritics, remove gender tags ((m/f), (k/m), (f/m/x)), remove seniority words, collapse whitespace
```

Invariants (property tests): deterministic; insensitive to case, diacritics, whitespace, legal suffix and location order; sensitive to company and normalized title.

## Database (SQLite, SQLAlchemy 2.0, Alembic) ([ADR-0002](adr/0002-sqlite-sqlalchemy.md))

```mermaid
erDiagram
    offers ||--o{ offers : "canonical_id"
    offers ||--o{ offer_scores : ""
    profiles ||--o{ offer_scores : ""
    offers ||--o| user_offer_state : ""
    offers ||--o{ offer_analyses : "M7"
    sync_runs
```

### `offers`

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `source` | TEXT NOT NULL | `mock`, `json`, `jjit_mcp`, … |
| `external_id` | TEXT NOT NULL | id in the source |
| `url` | TEXT | |
| `title`, `company` | TEXT NOT NULL | as published |
| `company_norm`, `title_norm` | TEXT NOT NULL | normalization output, used by search and fingerprint |
| `seniority`, `work_mode` | TEXT NOT NULL | enum values |
| `locations` | JSON | `["warszawa", "krakow"]` |
| `skills` | JSON | `[{"name": "c++", "level": "required"}]` |
| `salary_b2b_min`, `salary_b2b_max` | INTEGER NULL | PLN / month |
| `salary_emp_min`, `salary_emp_max` | INTEGER NULL | PLN / month, employment contract |
| `salaries` | JSON | full list incl. original currency / period |
| `description` | TEXT NULL | |
| `published_at`, `first_seen_at`, `last_seen_at` | DATETIME | UTC |
| `is_active` | BOOLEAN | false when a later sync of the same source no longer returns it |
| `fingerprint` | TEXT NOT NULL | |
| `canonical_id` | INTEGER NULL FK → offers.id | NULL = this row is canonical |
| `raw` | JSON NOT NULL | source payload for re-normalization |

Constraints and indexes: `UNIQUE(source, external_id)`, `INDEX(fingerprint)`, `INDEX(canonical_id)`, `INDEX(published_at)`, `INDEX(is_active)`.

Canonical selection: the first row stored with a given fingerprint is canonical; later rows with the same fingerprint get `canonical_id` pointing to it.

Denormalized salary columns exist so that salary filters and sorting stay plain indexed SQL; the `salaries` JSON keeps the full detail.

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
| `offer_id` | FK → offers.id | PK part |
| `profile_id` | FK → profiles.id | PK part |
| `score` | INTEGER 0–100 | `INDEX(profile_id, score)` |
| `breakdown` | JSON | `[{"criterion": "technology", "points": 30.5, "max": 35, "reason": "matched c++, python; missing cmake"}]` |
| `scoring_version` | TEXT | |
| `computed_at` | DATETIME | |

### `user_offer_state`

`offer_id` (PK, FK), `status` (`saved` / `applied` / `rejected` / `hidden`), `note` TEXT, `updated_at`. Attached to the canonical offer.

### `sync_runs`

`id`, `source`, `started_at`, `finished_at`, `status` (`running` / `succeeded` / `failed`), `fetched`, `created`, `updated`, `unchanged`, `deactivated`, `errors` JSON (`[{"external_id": "...", "error": "..."}]`).

### `offer_analyses` (M7, optional)

`offer_id`, `profile_id`, `model`, `prompt_version`, `result` JSON, `created_at`. Cache key `(offer_id, profile_id, model, prompt_version)`.

## Migrations

Alembic from the first table. Every schema change is a migration; tests run migrations on a fresh in-memory database, so the migration path itself is tested.
