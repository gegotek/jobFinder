# 04 — REST API contract

Endpoints, parameters and response shapes. Read before touching an endpoint or a frontend API call. What the parameters mean in domain terms (groups, live, score) is in [07-domain-rules.md](07-domain-rules.md).

Base path `/api/v1`, JSON, UTF-8. FastAPI generates `openapi.json`; the committed copy at `backend/openapi.json` is the contract, and the frontend's TypeScript types are generated from it. A test fails when the generated schema differs from the committed one.

Errors use `application/problem+json` (RFC 9457):

```json
{ "type": "about:blank", "title": "Not Found", "status": 404, "detail": "No offer with id 42" }
```

All API errors are problem+json, except the host check, which rejects the request earlier with plain text `400`.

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

Saved jobs are `GET /offers?status=saved,applied&include_inactive=true`, including expired ones; there is no separate endpoint.

### `GET /offers`

Returns groups: one representative offer per job ([07 §4](07-domain-rules.md#4-groups-in-search)). Query parameters, all optional:

**Row filters**: a group is returned if at least one of its rows passes.

| Param | Type | Notes |
|---|---|---|
| `q` | string | Free text over title, company and skills; case- and diacritic-insensitive |
| `skills` | csv | All listed skills present |
| `seniority`, `work_mode` | csv of enum | |
| `location` | string | City |
| `contract` | `b2b` \| `employment` | Which salaries count for `salary_min` and salary sorting, as in [07 §5 Salary](07-domain-rules.md#salary). Default: the profile's `preferred_contract` |
| `salary_min` | int | PLN / month; best eligible salary ≥ value |
| `source` | csv | |

**Group filters, sorting and paging**:

| Param | Type | Notes |
|---|---|---|
| `min_score` | int 0–100 | On the group score |
| `status` | csv of `saved,applied,rejected,hidden,none` | On the group state. Default: everything except `hidden` |
| `include_inactive` | bool | Default `false`: live groups only |
| `include_duplicates` | bool | Default `false`. `true` adds each group's other rows as `duplicates` |
| `sort` | `score` \| `-score` \| `published_at` \| `-published_at` \| `salary` \| `-salary` | Default `-score` |
| `page`, `page_size` | int | Default 1, 25; `page_size` ≤ 100 |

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
      "skills": [
        { "name": "c++", "level": "required" },
        { "name": "python", "level": "required" },
        { "name": "rust", "level": "required" },
        { "name": "cmake", "level": "required" }
      ],
      "salaries": [{ "contract": "b2b", "min_pln_month": 28000, "max_pln_month": 35000 }],
      "published_at": "2026-12-01T09:00:00Z",
      "score": 95,
      "status": "saved",
      "group_key": "3f9c…:lead",
      "duplicate_count": 1,
      "live": true
    }
  ],
  "total": 134,
  "page": 1,
  "page_size": 25
}
```

Each item is the group's representative row; `score`, `status` and `live` are group fields, and `total` counts groups.

In responses, no state is `status: null`. `none` is only a filter value. `duplicates` in the list is `null` unless `include_duplicates=true`. In the detail it is always a list.

### `GET /offers/{id}`

The list item plus `description`, `first_seen_at`, `last_seen_at`, `note`, the full score and duplicates:

```json
{
  "score": {
    "total": 95,
    "version": "1",
    "breakdown": [
      { "criterion": "technology", "points": 29.75, "max": 35, "reason": "required skills known 3/4 (missing rust); profile core skills 2/2" },
      { "criterion": "role_seniority", "points": 25, "max": 25, "reason": "seniority lead in profile; title contains 'technical lead'" },
      { "criterion": "salary", "points": 20, "max": 20, "reason": "b2b max 35000 ≥ 25000" },
      { "criterion": "work_mode", "points": 15, "max": 15, "reason": "remote" },
      { "criterion": "location", "points": 5, "max": 5, "reason": "remote (neutral)" }
    ]
  },
  "duplicates": [{ "id": 31, "source": "sample_other", "url": "..." }]
}
```

Points are shown with two decimals. `max` is the integer weight of that criterion.

An excluded offer has `"total": 0` and one breakdown entry: `{ "criterion": "exclusion", "points": 0, "max": 0, "reason": "excluded: …" }`. The reason starts with `excluded`.

`404` if the id does not exist. Any row of a group can be requested; `duplicates` lists the other rows of its group, and `status` / `note` are the group's state. In the detail, `score` belongs to the requested row; `live`, `status`, `note` and `duplicate_count` are group fields.

### `PUT /offers/{id}/state`

Request `{ "status": "applied", "note": "Sent CV 2026-12-10" }` (`status` required, `note` optional). Idempotent. Response `200` with `{"status", "note"}`. `PUT` without `note` clears the note. `422` for an unknown status.

### `DELETE /offers/{id}/state`

Clears the state of every row in the group. Returns `204`, also when there was no state. `404` for an unknown id.

### `GET /profile`, `PUT /profile`

```json
{
  "required_skills": ["c++", "python"],
  "nice_skills": ["cmake", "linux", "docker"],
  "avoid_skills": ["php"],
  "target_roles": ["tech lead", "technical lead", "architect", "software engineer"],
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

`GET /profile` before the first sync returns the normalized default profile and writes nothing. `PUT` then creates it, and the first sync keeps it.

### `GET /providers`

`[{ "name": "mock", "snapshot": true, "options": [] }, { "name": "json", "snapshot": false, "options": ["file"] }]`

### `POST /sync`

Request `{ "provider": "json", "options": { "file": "jjit-2026-12-13.json" } }`, or `{ "provider": "mock" }` for the sample data.

- `file` is a name inside `JOBFINDER_IMPORT_DIR`; any path that escapes it → `400`.
- The sync runs synchronously and returns `200` with the finished run. Payloads are small, so there is no job queue; if runs get slow, this becomes `202` plus polling `GET /sync-runs/{id}`, recorded in an ADR.

```json
{ "id": 7, "provider": "json", "sources": ["jjit_mcp"], "status": "succeeded",
  "fetched": 10, "created": 8, "updated": 2, "unchanged": 0, "deactivated": 0,
  "errors": [], "started_at": "...", "finished_at": "..." }
```

`400` for an unknown provider or invalid options. Any invalid record fails the run and changes nothing. An unreadable file also yields `failed`.

Malformed input (type, enum, range, unknown body field) → `422`. A well-formed sync request with an unknown provider, or unknown, missing or unusable options → `400`, with no sync run stored.

### `GET /sync-runs`

Newest first, `page` / `page_size`. Returns `{items, total, page, page_size}`, ordered by id descending.

## Versioning

Breaking changes go to `/api/v2`. Within v1 only additive changes are allowed.
