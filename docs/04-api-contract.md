# 04 — REST API contract

Base path `/api/v1`, JSON, UTF-8. FastAPI generates `openapi.json`; the committed copy at `backend/openapi.json` is the contract, and the frontend's TypeScript types are generated from it. A test fails when the generated schema differs from the committed one.

Errors use `application/problem+json` (RFC 9457):

```json
{ "type": "about:blank", "title": "Offer not found", "status": 404, "detail": "No offer with id 42" }
```

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness: `{"status": "ok"}` |
| GET | `/offers` | Search and list offers |
| GET | `/offers/{id}` | Offer detail |
| PUT | `/offers/{id}/state` | Set status and note |
| DELETE | `/offers/{id}/state` | Clear status and note |
| GET | `/profile` | Active profile |
| PUT | `/profile` | Replace active profile and re-score all offers |
| GET | `/providers` | Registered providers |
| POST | `/sync` | Run a sync |
| GET | `/sync-runs` | Sync history |
| GET | `/sync-runs/{id}` | One sync run |

Saved jobs are `GET /offers?status=saved,applied`; there is no separate endpoint.

### `GET /offers`

Query parameters (all optional):

| Param | Type | Notes |
|---|---|---|
| `q` | string | Matches title, company, skills (case/diacritic-insensitive) |
| `skills` | csv | All listed skills must be present |
| `seniority` | csv of enum | |
| `work_mode` | csv of enum | |
| `location` | string | City, normalized |
| `contract` | `b2b` \| `employment` | Applies to salary filter and sort |
| `salary_min` | int | PLN/month; offer max ≥ value |
| `source` | csv | |
| `min_score` | int 0–100 | |
| `status` | csv of `saved,applied,rejected,hidden,none` | Default: everything except `hidden` |
| `include_duplicates` | bool | Default `false` (canonical only) |
| `include_inactive` | bool | Default `false` |
| `sort` | `score` \| `-score` \| `published_at` \| `-published_at` \| `salary` \| `-salary` | Default `-score` |
| `page`, `page_size` | int | Default 1, 25; max page_size 100 |

Response `200`:

```json
{
  "items": [
    {
      "id": 12,
      "title": "C++ Technical Lead",
      "company": "Example Robotics",
      "url": "https://justjoin.it/job-offer/...",
      "source": "jjit_mcp",
      "seniority": "lead",
      "work_mode": "remote",
      "locations": ["warszawa"],
      "skills": [{ "name": "c++", "level": "required" }],
      "salaries": [{ "contract": "b2b", "min_pln_month": 28000, "max_pln_month": 35000 }],
      "published_at": "2026-12-01T09:00:00Z",
      "score": 97,
      "status": "saved",
      "duplicate_count": 1,
      "is_active": true
    }
  ],
  "total": 134,
  "page": 1,
  "page_size": 25
}
```

### `GET /offers/{id}`

The list item plus `description`, `first_seen_at`, `last_seen_at`, `note`, the full score and duplicates:

```json
{
  "score": {
    "total": 97,
    "version": "1",
    "breakdown": [
      { "criterion": "technology", "points": 35, "max": 35, "reason": "matched c++, python" },
      { "criterion": "role_seniority", "points": 25, "max": 25, "reason": "lead; title matches 'tech lead'" },
      { "criterion": "salary", "points": 20, "max": 20, "reason": "b2b max 35000 ≥ 25000" },
      { "criterion": "work_mode", "points": 15, "max": 15, "reason": "remote" },
      { "criterion": "location", "points": 2, "max": 5, "reason": "remote, no city match" }
    ]
  },
  "duplicates": [{ "id": 31, "source": "json", "url": "..." }]
}
```

`404` if the id does not exist. Requesting a duplicate's id returns that row, with `canonical_id` set.

### `PUT /offers/{id}/state`

Request `{ "status": "applied", "note": "Sent CV 2026-12-10" }` (`status` required, `note` optional). Idempotent. Response `200` with the stored state. `422` for an unknown status.

### `GET /profile`, `PUT /profile`

```json
{
  "required_skills": ["c++", "python"],
  "nice_skills": ["cmake", "linux", "docker"],
  "avoid_skills": ["php"],
  "target_roles": ["tech lead", "architect", "senior"],
  "seniority": ["senior", "lead", "principal"],
  "min_salary_pln_month": 25000,
  "preferred_contract": "b2b",
  "remote_ok": true,
  "locations": ["warszawa"],
  "excluded_companies": [],
  "excluded_keywords": ["embedded automotive"],
  "weights": { "technology": 35, "role_seniority": 25, "salary": 20, "work_mode": 15, "location": 5 }
}
```

`PUT` validates (weights are non-negative and sum to 100), stores the profile, re-scores synchronously and returns `200` with `{"profile": …, "rescored": 134}`.

### `GET /providers`

`[{ "name": "mock", "ready": true }, { "name": "json", "ready": true, "options": ["file"] }]`

### `POST /sync`

Request `{ "provider": "json", "options": { "file": "sample_jobs.json" } }`. `file` is resolved inside `JOBFINDER_IMPORT_DIR` only; any path that escapes it is rejected with `400`. In the MVP the sync runs synchronously and returns `200` with the finished sync run. Payloads stay small, so a job queue is unnecessary; if runs become slow, this becomes `202` plus polling `GET /sync-runs/{id}`, recorded in an ADR.

```json
{ "id": 7, "source": "json", "status": "succeeded", "fetched": 10, "created": 8, "updated": 2,
  "unchanged": 0, "deactivated": 0, "errors": [], "started_at": "...", "finished_at": "..." }
```

`400` for an unknown provider or invalid options. A malformed file yields `succeeded` with per-record `errors`, or `failed` when the file as a whole is unreadable.

### `GET /sync-runs`

Newest first, `page` / `page_size`.

## Versioning

Breaking changes go to `/api/v2`. Within v1 only additive changes are allowed.
