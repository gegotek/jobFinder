# 07 — Domain rules

The business rules implemented in `backend/app/domain` (milestone M1). **This is the only place these rules are written down**; other documents link here. To change a rule: edit it here, bump the version constant it names, and update the tests.

Contents: [Normalization](#1-normalization) · [Deduplication](#2-deduplication) · [Live offers](#3-live-offers) · [Groups in search](#4-groups-in-search) · [Scoring](#5-scoring) · [Versioning](#6-versioning)

## 1. Normalization

Applied by each provider's `normalize()` result before storage.

- **Salary**: one entry per contract type. Hourly × 168, yearly ÷ 12. Other currencies converted to PLN with a static rate table from configuration; the rate used is recorded with the offer. The gross flag is kept as published. An entry without `min` and `max` means the salary is hidden; it is kept, because it still names the contract type.
- **Seniority**: the source's field if it maps to a known value. Otherwise the first match in the title, checked in this order: `principal`, `architect` → principal; `lead`, `tech lead`, `staff` → lead; `senior` → senior; `mid`, `regular` → mid; `junior` → junior. No match → unknown. A known source value wins over the title, so "Lead Qt/QML Developer" published as senior stays senior.
- **Skills**: lowercase, trimmed, aliased (`cpp` → `c++`, `golang` → `go`, `k8s` → `kubernetes`, `js` → `javascript`, `c/c++` → `c++`, `amazon aws` → `aws`, `ms azure` → `azure`).
- **Cities**: lowercase, diacritics removed (`ł` → `l`), aliased (`warsaw` → `warszawa`).
- **Search text**: title, company and skill names, lowercase, diacritics removed, joined with spaces. Free-text search (`q`) matches against it.
- **Change detection**: a re-imported offer is unchanged when its normalized fields are equal, ignoring the query string of `url`: JJIT links carry a tracking id that differs in every export. The URL itself is stored as received.

## 2. Deduplication

Two offers are the same job when they share a `group_key`.

```
match_key = sha1( MATCH_KEY_VERSION | company_norm | title_norm | location_part )
group_key = match_key + ":" + group_seniority
```

| Part | Rule |
|---|---|
| `company_norm` | lowercase, diacritics removed, legal suffixes removed (`sp. z o.o.`, `s.a.`, `gmbh`, `ltd`, `inc`), whitespace collapsed |
| `title_norm` | lowercase, diacritics removed, gender tags removed (`(m/f)`, `(k/m)`, `(f/m/x)`); split into tokens on whitespace and `/ , \| ( ) - –` (keeping `c++`, `c#`, `.net` whole); seniority tokens dropped (`intern junior mid regular senior staff lead principal expert`); de-duplicated, **sorted**, joined with one space |
| `location_part` | `remote` for remote offers; otherwise the sorted normalized cities joined with `,` |
| `group_seniority` | the offer's seniority if known. If unknown: the single known seniority among offers sharing its `match_key` when exactly one exists, else `unknown` |

Consequences:

- "C++ Technical Lead" and "Technical Lead C++ (m/f)" match (`c++ technical`).
- Remote offers match regardless of their city lists.
- "Senior C++ Dev" and "Junior C++ Dev" at one company stay separate; an offer with unknown seniority joins the only known one.
- Groups can change: when a second known seniority appears under a `match_key`, offers with unknown seniority leave the group and form their own.
- `group_key` is recomputed on each sync for every touched `match_key`: the key of each upserted offer **and**, when its company, title or location changed, the key it had before. Otherwise offers left under the old key would keep a seniority inherited from an offer that is no longer there.

Invariants (property-tested): `match_key` ignores case, diacritics, whitespace, legal suffixes, gender tags, title word order and, for remote offers, locations; it changes with company and title tokens. A group never mixes two different known seniorities.

## 3. Live offers

- **Snapshot sources** (each sync returns the full current state): an offer missing from a later sync of its source gets `is_active = false`.
- **Partial sources** (e.g. one assisted JJIT search): nothing is deactivated; an offer stops being live `JOBFINDER_OFFER_TTL_DAYS` (default 30) after `last_seen_at`.
- **Expiry**: each sync sets `expires_at` to the earlier of the expiry date published by the source (if any) and, for partial sources, the TTL date above. Empty when neither applies.
- An offer is **live** when `is_active` and (`expires_at` is empty or later than now). `now` comes from the `Clock` port.

## 4. Groups in search

The offer list shows groups, not rows.

1. **Row filters** select rows: `q`, `skills`, `seniority`, `work_mode`, `location`, `contract` / `salary_min`, `source`. A group is a candidate when at least one of its rows passes.
2. **Group fields** are computed from the passing rows:
   - `score` = highest score among the **live** passing rows; if none is live (only with `include_inactive`), highest among all passing rows;
   - `live` = any of them is live;
   - `status` and `note` = the most recently updated state among **all** rows of the group.
3. **Group filters** use group fields: `status`, `min_score`, `include_inactive` (default: live groups only). Sorting uses group fields too.
4. **Representative**: the passing row that is live, then has the highest score, then the latest `last_seen_at`, then the lowest id. Because both the group score and the representative prefer live rows, the representative's score equals the group score: a dead row with a higher score never inflates the score shown next to a live row. The other rows of the group are its **duplicates**.

Nothing about representation is stored, so a row going inactive never hides a live duplicate.

## 5. Scoring

`score(offer, profile)` returns a total 0–100 and a breakdown: one entry per criterion with points, maximum and a human-readable reason.

- **Exclusions first**: an offer from an excluded company, or whose title contains an excluded keyword, scores 0 with reason `excluded`.
- Otherwise each criterion yields a fraction 0..1, multiplied by its weight; the total is the rounded sum.
- **Weights** live in the profile: non-negative, summing to 100. Defaults: technology 35, role + seniority 25, salary 20, work mode 15, location 5.
- **Missing data scores neutrally** (0.5) unless a rule says otherwise, so incomplete offers are neither buried nor promoted.

### Technology

- `coverage` = share of the offer's **required** skills that appear in the profile's `required_skills` or `nice_skills`. Offer lists no required skills → 0.5.
- `core` = share of the profile's `required_skills` that appear anywhere in the offer. Profile has no required skills → 0.5.
- Fraction = `0.6 × coverage + 0.4 × core`.
- An offer-required skill on the profile's `avoid_skills` list → 0.

So an offer requiring C++, Rust, CUDA and Go scores lower than one requiring only C++, for a C++ / Python profile.

### Role and seniority

- Seniority matches when the offer's seniority is in the profile's list (unknown never matches).
- Role matches when the lowercase title contains one of the profile's `target_roles`.
- Both → 1.0; one → 0.6; neither → 0.

### Salary

- **Eligible salaries**: only entries with an amount count; a hidden salary is not eligible. Profile prefers `employment` → employment salaries only. Profile prefers `b2b` → both, with employment **gross** compared 1:1 with B2B **net** (a deliberate simplification).
- **Best** = the highest maximum among eligible salaries (the minimum when an entry has no maximum).
- No profile minimum → 1.0. No eligible salary → 0.5. Best ≥ minimum → 1.0. Below that, linear down to 0 at 70% of the minimum.
- The reason names the salary used, e.g. `employment max 30000 (gross, 1:1) ≥ 25000`.

### Work mode

- Remote → 1.0 if the profile accepts remote, else 0.
- Hybrid → 0.6 if a city matches the profile's locations, else 0.
- On-site → 1.0 if a city matches, else 0.
- Unknown → 0.5.

### Location

- Remote → 1.0. Remoteness is already scored under work mode, so location is neutral here.
- Otherwise → 1.0 if any city matches the profile's locations, else 0.

## 6. Versioning

- `SCORING_VERSION` changes with any rule in [Scoring](#5-scoring). Stored scores with an older version are recomputed at startup.
- `MATCH_KEY_VERSION` changes with any rule in [Deduplication](#2-deduplication). Keys are recomputed by a one-off command (`jobfinder rekey`).
