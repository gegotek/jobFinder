# 05 — Implementation roadmap

The order of work and the current milestone. Read before starting any task.

Each milestone is a vertical slice that ends green: tests pass, linters pass, docs updated, PR reviewed by the second agent and merged by the user. Work inside a milestone is test-first.

**Current milestone: M5**. M0, spike S1, M1, M2, M3 and M4 are done.

The docs are frozen after the second design review (2026-12-11): further changes come from S1 findings and from code and tests, not from more review rounds.

## S1 — Spike: real JJIT connector output

Find out what the official JJIT connector actually returns before the domain model is built into code. Procedure and findings: [spikes/S1-jjit-mcp-output.md](spikes/S1-jjit-mcp-output.md).

**Done when** the findings section answers every question in the spike doc, and the import schema, sample data, [jjit-mcp-import.md](jjit-mcp-import.md) and [07-domain-rules.md](07-domain-rules.md) are adjusted to match. M1 starts only after that.

## M0 — Foundation

- Repo layout: `backend/` (uv, `pyproject.toml`, `app/` package with empty layers), `frontend/` (Vite React TS + Tailwind), `data/`, `docs/`.
- Tooling: ruff (lint + format), mypy (strict on `domain` and `application`), import-linter contracts, pytest + pytest-socket + hypothesis, vitest + Testing Library + MSW, pre-commit.
- `docker-compose.yml` (backend + frontend, SQLite volume), `.env.example`.
- GitHub Actions: backend lint + types + tests, frontend lint + tests.
- `GET /health` end-to-end as the tracer bullet: one test in each layer it touches.

**Done when** `docker compose up` serves `/api/v1/health` and the frontend renders a page that calls it; CI is green.

## M1 — Domain

- Enums, `Skill`, `Salary`, `JobOffer`, `Profile`, `Weights`.
- Normalization helpers: salary conversion, seniority inference, skill and city aliases.
- `match_key()` and `group_seniority()` with property tests.
- `score()` with breakdown, exclusions, `SCORING_VERSION`.

**Done when** every rule in [07-domain-rules.md](07-domain-rules.md) has a unit test; domain coverage ≥ 90%.

## M2 — Persistence and sync

- SQLAlchemy models + first Alembic migration.
- `SqlAlchemyOfferRepository`, tested on in-memory SQLite (no separate in-memory fake).
- `mock` provider (snapshot, reads `JOBFINDER_SAMPLE_FILE`), `json` provider (reads from `JOBFINDER_IMPORT_DIR`, validates with Pydantic models kept in step with [import-schema.json](import-schema.json) by a contract test, snapshot only if the file says so). See [ADR-0009](adr/0009-import-validation.md).
- `SyncOffers` use case: upsert, regrouping, deactivation for snapshot providers, TTL expiry for partial ones, per-record errors, `SyncRun`.
- Default profile seeded on the first sync. It is not replaced when one is already stored.
- CLI: `jobfinder sync --provider mock`, `jobfinder sync --provider json --file <name>`, `jobfinder rescore`, `jobfinder rekey`. These commands apply migrations before operating on the database.

**Done when** running `jobfinder sync --provider mock` twice gives identical offer counts and the second run reports 0 created.

## M3 — REST API

- All endpoints from [04-api-contract.md](04-api-contract.md), problem+json errors, committed `openapi.json` + drift test.
- `OfferRepository.search`, `get` and `set_state`. The default profile already exists from the first sync.

**Done when** every endpoint has request/response tests against a migrated in-memory database.

## M4 — Dashboard

- Generated API types; TanStack Query hooks.
- Offers page: filters in URL, sort, pagination, score badge.
- Offer detail drawer: breakdown, duplicates, status + note.
- Saved page (`status=saved,applied`, including expired offers), Profile page (form + weights), Sync page (run import, history).

**Done when** the acceptance examples in [01-requirements.md](01-requirements.md#acceptance-examples) work by hand in the browser and component tests cover filters, state changes and profile save.

**MVP complete after M4.**

## M5 — First real data

- [jjit-mcp-import.md](jjit-mcp-import.md): a prompt for Claude.ai with the official Just Join IT connector, producing a file valid against [import-schema.json](import-schema.json) with `source: "jjit_mcp"`, imported with the `json` provider.
- In parallel (user): ask team@justjoin.it whether official programmatic access exists for personal use.

**Done when** `jobfinder validate --file <name>` accepts a valid export and lists every bad record without writing anything; a golden test normalizes a synthetic `jjit_mcp` fixture shaped like the [S1 export](spikes/S1-jjit-mcp-output.md); a real export made with the current prompt imports with status `succeeded`, its offers appear ranked in the dashboard, and importing it again reports 0 created.

## M6 — Automation

Only once a source can be fetched automatically within its terms.

- APScheduler in-process job per eligible provider (interval configurable, default 6 h).
- "New since last visit" marker; failed-run surfacing in the UI.
- Playwright smoke E2E (import → list → save).

## M7 — Optional LLM analysis

- `OfferAnalyzer` port, `NullAnalyzer` default, Claude adapter behind `JOBFINDER_LLM_ENABLED` + `ANTHROPIC_API_KEY` ([ADR-0007](adr/0007-optional-llm.md)).
- Per-offer analysis on demand (summary, hidden requirements, fit narrative), cached in `offer_analyses`; never alters the score.

## Agent split

Roles are defined in [AGENTS.md](../AGENTS.md#roles).

- Claude Code owns requirements, architecture, planning, and code review.
- Grok Build / Cursor checks the architecture independently, then implements, tests, and debugs.
- Agents take turns on a branch; one agent edits a given file at a time. A second agent reviews the PR with the `code-review` skill before the user merges.
