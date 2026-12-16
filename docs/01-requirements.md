# 01 — Requirements

What JobFinder must do and how well. Read before changing behaviour or scope. Rules behind the requirements are in [07-domain-rules.md](07-domain-rules.md).

## Goal

A personal tool that answers "which current IT offers are worth my time, and why?". It collects offers from permitted sources, normalizes and deduplicates them, ranks them against a profile with an explainable score, and tracks what the user saved or applied to.

Target profile for sample data and defaults: C++ / Python, Technical Lead / Senior / Architect, remote, B2B.

## MVP (v1)

| ID | Requirement | Milestone |
|---|---|---|
| F1 | Fetch offers through interchangeable providers: `mock` (reads `data/sample_jobs.json`) and `json` (imports a file validated against [import-schema.json](import-schema.json)). | M2 |
| F2 | Normalize every offer to one `JobOffer`: salary per contract type in PLN per month, seniority, work mode, locations, skills with required / nice-to-have level. | M1 |
| F3 | Deduplicate: re-importing an offer updates it; the same job from another source joins the same group and is shown once. | M1–M2 |
| F4 | Deterministic match score 0–100 against the active profile, with a per-criterion breakdown, editable weights and exclusions. | M1 |
| F5 | Dashboard: offer list with filters (text, skills, seniority, work mode, location, minimum salary, contract, source, minimum score, status), sorting (score, date, salary), offer detail with score breakdown and duplicates. | M3–M4 |
| F6 | Saved jobs: status `saved / applied / rejected / hidden` and a note per job. | M3–M4 |
| F7 | Manual sync from the API and the CLI; every run is logged with counts and errors. | M2–M3 |
| F8 | Profile editing in the UI (skills, salary, contract, work mode, locations, seniority, exclusions, weights); saving re-scores all offers. | M3–M4 |

## Later

| Version | Items |
|---|---|
| v1.x (M5) | First real data: assisted import through the official JJIT connector in Claude.ai ([jjit-mcp-import.md](jjit-mcp-import.md)); optional parser for the user's JJIT alert e-mails. |
| v1.x (M6) | Scheduled refresh for sources that allow automated fetching; "new since last visit" marker; Playwright E2E. |
| v2 (M7) | Optional LLM analysis (summary, hidden requirements, CV fit); e-mail notifications; more sources (No Fluff Jobs, foreign boards). |
| v3 | Salary trend analytics, multiple users, authentication, cloud hosting, PostgreSQL. |

**Out of scope**: scraping or undocumented APIs ([ADR-0004](adr/0004-data-source-policy.md)); applying to jobs on the user's behalf; microservices.

## Non-functional requirements

| ID | Requirement |
|---|---|
| N1 | Single user, local, no authentication in v1. Reachable only from the same machine: the server binds to `127.0.0.1`, Docker publishes ports as `127.0.0.1:<port>:<port>`, and the API rejects unknown `Host` headers ([02 Deployment](02-architecture.md#deployment-and-local-security)). |
| N2 | Starts and passes all tests with no network access and no LLM key. |
| N3 | Every external dependency (HTTP, files, clock, LLM, e-mail) sits behind a port with a test double. |
| N4 | `GET /offers` over 10k offers with typical filters responds in < 300 ms on a laptop. |
| N5 | Scoring and deduplication are deterministic and versioned ([07 §6](07-domain-rules.md#6-versioning)). |
| N6 | The raw source payload is stored, so offers can be re-normalized without re-fetching. |
| N7 | `docker compose up` starts backend and frontend; data persists in a mounted volume. |

## Acceptance examples

Offer ids refer to [data/sample_jobs.json](../data/sample_jobs.json); scores use the default profile from [04-api-contract.md](04-api-contract.md#get-profile-put-profile).

**Sync**
- Running `jobfinder sync --provider mock` twice yields the same number of offers; the second run reports 0 created and all offers unchanged.
- Two assisted imports with different search filters: offers from the first stay live after the second; they expire `JOBFINDER_OFFER_TTL_DAYS` after they were last seen, or on the expiry date published by the source if that is earlier.
- Re-importing an offer whose URL differs only in its query string reports it as unchanged.
- `sample-013` has a published expiry date in the past: it is imported but absent from the default list.

**Deduplication**
- `sample-001` "C++ Technical Lead" and `other-7781` "Technical Lead C++ (m/f)" form one group: shown once, with one duplicate in the detail view.
- `sample-002` "Senior C++ Software Engineer" (remote, Kraków + Wrocław) and `other-7790` "C++ Software Engineer" (remote, Kraków, no seniority) form one group.
- If a group's representative goes inactive while another row stays live, the group stays in the default list, represented by the live row.

**Scoring**
- `sample-001` (C++ required, remote, B2B 28–35k) scores higher than `sample-005` (Java, on-site Kraków, no salary); the breakdown lists each criterion's points.
- `sample-011` (requires C++, Rust, CUDA, Go) scores lower on technology than `sample-007` (requires C++, Linux).
- `sample-006` contains the excluded keyword "embedded automotive" and scores 0 with reason `excluded`.
- With `preferred_contract = employment`, an offer with only a B2B salary gets neutral salary points (0.5). With `b2b`, an offer with only employment 30 000 gross counts as 30 000 against the minimum.
- A remote offer gets full location points regardless of its cities.
- `sample-012` has a hidden salary and gets neutral salary points (0.5).

**State**
- Marking an offer `hidden` removes its group from the default list; it stays reachable with `status=hidden`.
