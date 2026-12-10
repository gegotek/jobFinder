# 01 — Requirements

## Goal

A personal tool that answers "which current IT offers are worth my time, and why?". It collects offers from permitted sources, normalizes and deduplicates them, ranks them against a profile with an explainable score, and tracks what the user saved or applied to.

Target profile for sample data and defaults: C++ / Python, Technical Lead / Senior / Architect, remote, B2B.

## Scope

### MVP (v1)

| ID | Requirement | Milestone |
|---|---|---|
| F1 | Fetch offers through interchangeable providers: `MockProvider` (deterministic fixtures) and `JsonFileProvider` (file import validated against [import-schema.json](import-schema.json)). | M2 |
| F2 | Normalize every offer to one `JobOffer`: salary per contract type (B2B / employment) converted to PLN per month, seniority, work mode, locations, skills with required / nice-to-have level. | M1 |
| F3 | Deduplicate: re-importing the same offer updates it (key `(source, external_id)`); the same job seen in another source links to one canonical offer (key `fingerprint`). | M1–M2 |
| F4 | Deterministic match score 0–100 against the active profile with a per-criterion breakdown. Default weights: technology 35, role + seniority 25, salary 20, work mode 15, location 5. Exclusions (company, keyword) force score 0. | M1 |
| F5 | Dashboard: offer list with filters (text, skills, seniority, work mode, location, minimum salary, contract, source, minimum score, status), sorting (score, date, salary), offer detail with score breakdown and duplicates. | M3–M4 |
| F6 | Saved jobs: per-offer status `saved / applied / rejected / hidden` and a note. | M3–M4 |
| F7 | Manual sync from the API and CLI; every run is logged (counts, errors). | M2–M3 |
| F8 | Profile editing in the UI (skills, salary, work mode, locations, seniority, exclusions, weights); saving re-scores all offers. | M3–M4 |

### Later

| Version | Items |
|---|---|
| v1.x (M5) | First real data: assisted import through the official JJIT MCP connector in Claude.ai ([jjit-mcp-import.md](jjit-mcp-import.md)); optional parser for the user's JJIT e-mail alerts. |
| v1.x (M6) | Scheduled refresh (APScheduler) for sources that allow automated fetching; "new since last visit" marker; Playwright E2E. |
| v2 (M7) | Optional LLM analysis (summary, hidden requirements, CV fit narrative); e-mail notifications; more sources (No Fluff Jobs, foreign boards). |
| v3 | Salary trend analytics, multiple users, auth, cloud hosting, PostgreSQL. |

### Out of scope

Scraping or undocumented APIs ([ADR-0004](adr/0004-data-source-policy.md)); applying to jobs on the user's behalf; microservices.

## Non-functional requirements

| ID | Requirement |
|---|---|
| N1 | Single user, runs locally, binds to `127.0.0.1`, no authentication in v1. |
| N2 | Starts and passes all tests with no network access and no LLM key. |
| N3 | Every external dependency (HTTP, files, clock, LLM, e-mail) sits behind a port with a test double. |
| N4 | `GET /offers` over 10k offers with typical filters responds in < 300 ms on a laptop. |
| N5 | Scoring and fingerprinting are deterministic and versioned (`scoring_version`, `fingerprint_version`). |
| N6 | The raw source payload is stored so offers can be re-normalized without re-fetching. |
| N7 | `docker compose up` starts backend and frontend; data persists in a mounted volume. |

## Acceptance examples

- Importing `data/sample_jobs.json` twice yields the same number of offers; the second sync run reports 0 created and N updated.
- For the default profile, "C++ required, remote, B2B 28–35k PLN" scores higher than "Java required, on-site Kraków, no salary", and the breakdown lists each criterion's points.
- Marking an offer `hidden` removes it from the default list; it stays reachable with `status=hidden`.
- An offer from an excluded company scores 0 with breakdown reason `excluded`.
- `data/sample_jobs.json` contains two entries for the same job from different sources; the dashboard shows it once, with one duplicate in the detail view.
