# 07 — Domain rules

The business rules implemented in `backend/app/domain` (milestone M1). **This is the only place these rules are written down**; other documents link here. To change a rule: edit it here, bump the version constant it names, and update the tests.

Contents: [Normalization](#1-normalization) · [Deduplication](#2-deduplication) · [Live offers](#3-live-offers) · [Groups in search](#4-groups-in-search) · [Scoring](#5-scoring) · [Versioning](#6-versioning)

## 1. Normalization

Applied by each provider's `normalize()` result before storage.

- **Salary**: one entry per contract type. When several published entries share a contract type (possible because `other` collects several types), keep the one with the highest amount: its maximum, or its minimum when it has no maximum. An entry that has an amount wins over a hidden one. Ties keep the first. An entry without `min` and `max` means the salary is hidden; it is kept, because it still names the contract type. The gross flag is kept as published.
- **Salary amounts**: `amount × rate × period factor`, rounded once, half up, to whole PLN per month. Period factors: hour × 168, month × 1, year ÷ 12. PLN uses rate 1; every other currency uses the static rate table from configuration, and that rate is recorded on the entry as `rate_to_pln`. An unknown currency is an error for that record.
- **Seniority**: the source's field if it maps to a known value. Otherwise the first match in the title, checked in this order: `principal`, `architect` → principal; `lead`, `tech lead`, `staff` → lead; `senior` → senior; `mid`, `regular` → mid; `junior` → junior. No match → unknown. A known source value wins over the title, so "Lead Qt/QML Developer" published as senior stays senior. Seniority words match as whole tokens, split the same way as `title_norm` ([§2](#2-deduplication)), so "Middleware" is not `mid` and "Leading Edge" is not `lead`. When the title names a level, that level is the offer's grouping seniority ([§2](#2-deduplication)). The offer's own `seniority` stays as resolved here.
- **Skills**: lowercase, trimmed, aliased (`cpp` → `c++`, `golang` → `go`, `k8s` → `kubernetes`, `js` → `javascript`, `c/c++` → `c++`, `amazon aws` → `aws`, `ms azure` → `azure`). Diacritics are kept. A blank name is dropped. After aliasing, a repeated name is stored once and `required` wins over `nice_to_have`. Order of first appearance is kept.
- **Cities**: lowercase, diacritics removed (`ł` → `l`), aliased (`warsaw` → `warszawa`). A blank name is dropped. Duplicates are dropped; order of first appearance is kept.
- **Search text**: title, company and skill names, lowercase, diacritics removed, joined with spaces. Free-text search (`q`) matches against it.
- **Change detection**: a re-imported offer is unchanged when its normalized fields are equal, ignoring `raw` and the query string of `url`. JJIT links carry a tracking id that differs in every export, and `raw` contains the same URL. The URL itself is stored as received.

## 2. Deduplication

Two offers are the same job when they share a `group_key`.

```
match_key = sha1_hex(utf8( MATCH_KEY_VERSION | company_norm | title_norm | location_part ))
group_key = match_key + ":" + group_seniority
```

The four parts are joined with `|`.

| Part | Rule |
|---|---|
| `company_norm` | lowercase, diacritics removed, whitespace collapsed. Legal suffixes are then removed only at the end, repeatedly. A suffix is a trailing phrase (`sp. z o.o.`, `s.a.`, `p.s.a.`, `gmbh`, `ltd`, `inc`, `sp. k.`), with or without dots and inner spaces, bounded on the left by the start of the name, whitespace or a comma (`Foo, Inc.`). It is not cut out of a word. A name that is only a suffix is kept. "Zinc" and "VISA" are unchanged |
| `title_norm` | lowercase, diacritics removed; gender tags removed — parentheses holding two or more single letters from `m f k w d x n`, separated by `/` (for example `(m/f)`, `(k/m)`, `(k/m/d)`, `(f/m/x)`); split into tokens on whitespace and `/ , \| ( ) - –` (keeping `c++`, `c#`, `.net` whole); seniority tokens dropped (`intern junior mid regular senior staff lead principal expert`); de-duplicated, **sorted**, joined with one space |
| `location_part` | `remote` for remote offers; otherwise the sorted normalized cities joined with `,`. Empty when a non-remote offer has no cities |
| grouping seniority | the level found in the title when the title names one ([§1](#1-normalization)); otherwise the offer's own `seniority` |
| `group_seniority` | resolved from the grouping seniorities of the offers that share a `match_key`. An offer keeps its own grouping seniority when that value is known. When it is unknown: the single distinct known grouping seniority among those offers, if there is exactly one; otherwise `unknown` |

Consequences:

- "C++ Technical Lead" and "Technical Lead C++ (m/f)" match (`c++ technical`).
- Remote offers match regardless of their city lists.
- "Senior C++ Dev" and "Junior C++ Dev" at one company stay separate, because their titles name different levels, even when a board publishes both as the same seniority. "Senior Developer – Computer Vision" and "Lead Developer – Computer Vision", both published as senior, are different groups for the same reason. "Lead C++ Developer" published as senior on one board and lead on another is one group: the title names the level. The offer's own seniority, used to filter, score and display, stays as published.
- An offer whose title names no level and whose seniority is unknown joins the only known grouping seniority under its `match_key`.
- Groups can change: when a second known grouping seniority appears under a `match_key`, offers with unknown grouping seniority leave the group and form their own.
- `group_key` is recomputed on each sync for every touched `match_key`: the key of each upserted offer **and**, when its company, title or location changed, the key it had before. Otherwise offers left under the old key would keep a seniority inherited from an offer that is no longer there.

Invariants (property-tested): `match_key` ignores case, diacritics, whitespace, legal suffixes, gender tags, title word order and, for remote offers, locations; it changes with company and title tokens. A group never holds two different known grouping seniorities.

## 3. Live offers

- **Snapshot sources** (each sync returns the full current state): an offer missing from a later sync of its source gets `is_active = false`.
- **Whole file**: every record is checked before anything is written. One invalid record, including a repeated `(source, external_id)` or a record without a source and id, fails the run, lists every error, and leaves the stored offers unchanged. A title or company that is only spaces, or an amount above 1 000 000 000, is invalid even though the import schema allows it.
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

Row-filter details:

- `q` is folded with `fold_text` and split on whitespace. Every word must occur in `search_text` as a literal substring.
- `skills` and `location` are normalized like offer data (`cpp` → `c++`, `Warsaw` → `warszawa`). A skill matches at either level. Blank filter values are ignored.
- `contract` alone filters nothing. It selects which salaries count for `salary_min` and salary sorting.

Group details:

- Sorting by `salary` or `published_at` uses the representative's value. Missing values come last in both directions. Ties are ordered by representative id, ascending.
- Duplicates are all other rows of the group, including rows that fail the filters or are not live.
- When two states in a group have the same `updated_at`, the higher offer id wins. Setting state always refreshes `updated_at`, so the last write wins for the group.
- Clearing state removes the state of every row in the group. Otherwise an older status on a duplicate would reappear.

## 5. Scoring

`score(offer, profile)` returns a total 0–100 and a breakdown: one entry per criterion with points, maximum and a human-readable reason. `score()` expects an offer and a profile that are already normalized. A normalized profile stores each skill and each city once, after aliasing, in the order of first appearance, so `cpp` followed by `c++` is one skill.

- **Exclusions first**: an offer whose company matches an excluded company under `company_norm` (so `XTB` excludes `XTB S.A.`), or whose title contains an excluded keyword as a whole phrase, scores 0. The breakdown is one entry: criterion `exclusion`, points 0, max 0, reason starting with `excluded`.
- **Whole phrase** (excluded keywords and `target_roles`): fold the text (lowercase, diacritics removed, including `ł` → `l`) and collapse whitespace, including non-breaking spaces. The folded phrase must not touch a word character (letter, digit or `_`) on the left, nor a word character, `+` or `#` on the right. A multi-word phrase matches as that phrase. So `java` does not match "JavaScript Developer", `c` does not match `C++`, and `architect` does not match "Architecture".
- Otherwise each criterion yields a fraction 0..1, multiplied by its integer weight. Points in the breakdown are that product shown with 2 decimals. The total is the sum of the exact fractions, rounded half up to a whole number — not the sum of the already-rounded points.
- **Weights** live in the profile: non-negative, summing to 100. Defaults: technology 35, role + seniority 25, salary 20, work mode 15, location 5. A criterion whose weight is 0 is still listed.
- **Missing data scores neutrally** (0.5) unless a rule says otherwise, so incomplete offers are neither buried nor promoted.

### Technology

- `coverage` = share of the offer's **required** skills that appear in the profile's `required_skills` or `nice_skills`. Offer lists no required skills → 0.5.
- `core` = share of the profile's `required_skills` that appear anywhere in the offer. Profile has no required skills → 0.5.
- Fraction = `0.6 × coverage + 0.4 × core`.
- An offer-required skill on the profile's `avoid_skills` list → 0. The reason names that skill.

So an offer requiring C++, Rust, CUDA and Go scores lower than one requiring only C++, for a C++ / Python profile.

### Role and seniority

- Seniority matches when the offer's seniority is in the profile's list (unknown never matches).
- Role matches when one of the profile's `target_roles` matches the title as a whole phrase (the boundary rule above).
- Both → 1.0; one → 0.6; neither → 0.

### Salary

- **Eligible salaries**: only entries with an amount count; a hidden salary is not eligible. `mandate` and `other` are never eligible. Profile prefers `employment` → employment salaries only. Profile prefers `b2b` → `b2b` and employment, with employment **gross** compared 1:1 with B2B **net** (a deliberate simplification).
- **Best** = the highest maximum among eligible salaries (the minimum when an entry has no maximum). When two eligible entries share that amount, the reason names the preferred contract.
- No profile minimum → 1.0. This is checked first, so it also holds when the salary is hidden or there is no eligible entry. Otherwise: no eligible salary → 0.5; best ≥ minimum → 1.0; below that, linear down to 0 at 70% of the minimum.
- The reason names the salary used, e.g. `employment max 30000 (gross, 1:1) ≥ 25000`.

### Work mode

| Work mode | Cities | Fraction |
|---|---|---|
| Remote | any | 1.0 if the profile accepts remote, else 0 |
| Hybrid | none | 0.5 (missing data) |
| Hybrid | at least one | 0.6 if a city matches the profile's locations, else 0 |
| On-site | none | 0.5 (missing data) |
| On-site | at least one | 1.0 if a city matches, else 0 |
| Unknown | any | 0.5 |

### Location

| Work mode | Cities | Fraction |
|---|---|---|
| Remote | any | 1.0. Remoteness is already scored under work mode, so location is neutral here |
| Hybrid or on-site | none | 0.5 (missing data) |
| Unknown | none | 0.5 (missing data) |
| Not remote | at least one | 1.0 if any city matches the profile's locations, else 0 |

## 6. Versioning

- `SCORING_VERSION` changes with any rule in [Scoring](#5-scoring). Stored scores with an older version are recomputed at startup.
- `MATCH_KEY_VERSION` changes with any rule in [Deduplication](#2-deduplication). Keys are recomputed by a one-off command (`jobfinder rekey`).
- Both constants start at `"1"`. The clarifications in this document landed before any score or key was stored, so they do not bump either constant.
