# 05 — Implementation roadmap

Each milestone is a vertical slice that ends green: tests pass, linters pass, docs updated, PR reviewed by the second agent and merged by the user. Work inside a milestone is test-first.

**Current milestone: M0** (docs merged, no code yet).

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
- `fingerprint()` with property tests.
- `score()` with breakdown, exclusions, `SCORING_VERSION`.

**Done when** every rule in [02-architecture.md](02-architecture.md#scoring-model) and [03-data-model.md](03-data-model.md) has a unit test; domain coverage ≥ 90%.

## M2 — Persistence and sync

- SQLAlchemy models + first Alembic migration.
- `SqlAlchemyOfferRepository` + `InMemoryOfferRepository` (test fake), both passing one shared contract test suite.
- `MockProvider`, `JsonFileProvider` (validates against [import-schema.json](import-schema.json)).
- `SyncOffers` use case: upsert, canonical linking, deactivation, per-record errors, `SyncRun`.
- CLI: `jobfinder sync --provider json --file data/sample_jobs.json`, `jobfinder rescore`.

**Done when** importing `data/sample_jobs.json` twice gives identical offer counts and the second run reports 0 created.

## M3 — REST API

- All endpoints from [04-api-contract.md](04-api-contract.md), problem+json errors, committed `openapi.json` + drift test.
- Default profile seeded on first start.

**Done when** every endpoint has request/response tests against a migrated in-memory database.

## M4 — Dashboard

- Generated API types; TanStack Query hooks.
- Offers page: filters in URL, sort, pagination, score badge.
- Offer detail drawer: breakdown, duplicates, status + note.
- Saved page (`status=saved,applied`), Profile page (form + weights), Sync page (run import, history).

**Done when** the acceptance examples in [01-requirements.md](01-requirements.md#acceptance-examples) work by hand in the browser and component tests cover filters, state changes and profile save.

**MVP complete after M4.**

## M5 — First real data

- [jjit-mcp-import.md](jjit-mcp-import.md): a prompt for Claude.ai with the official Just Join IT connector, producing a file valid against `import-schema.json`; imported via the JSON provider with `source: "jjit_mcp"`.
- Optional: `JjitEmailAlertProvider` reading the user's own JJIT alert e-mails over IMAP (port + fake, fixtures from real e-mails with personal data removed). Needs its own ADR.
- In parallel (user): ask team@justjoin.it whether official programmatic access exists for personal use.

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
