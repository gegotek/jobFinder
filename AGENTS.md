# AGENTS.md

JobFinder is a personal, single-user web app that collects IT job offers, normalizes them into one model, deduplicates them and ranks them against the user's profile with a deterministic, explainable score. First source: Just Join IT (JJIT). Stack: Python 3.12 + FastAPI + SQLAlchemy 2.0 + SQLite (backend), React + TypeScript + Vite + Tailwind + TanStack Query (frontend), pytest / vitest, Docker Compose.

This file is the single source of truth for every coding agent (Claude Code, Cursor, Grok, Codex). Tool-specific files only point here.

## Roles

- Claude Code owns requirements, architecture, planning, and code review.
- Grok Build / Cursor checks the architecture independently, then implements, tests, and debugs.
- This file is the shared policy. Tool mechanics stay in `CLAUDE.md` and `.cursor/rules/`.

## Status

The current milestone is in [docs/05-roadmap.md](docs/05-roadmap.md). Check it before starting work.

## Where to look

- Changing behaviour or scope → [docs/01-requirements.md](docs/01-requirements.md)
- Adding a module, layer or dependency → [docs/02-architecture.md](docs/02-architecture.md)
- Touching normalization, deduplication, search grouping or scoring → [docs/07-domain-rules.md](docs/07-domain-rules.md)
- Touching tables, migrations or the `JobOffer` model → [docs/03-data-model.md](docs/03-data-model.md)
- Touching an endpoint or a frontend API call → [docs/04-api-contract.md](docs/04-api-contract.md)
- Writing tests or test doubles → [docs/06-testing-strategy.md](docs/06-testing-strategy.md)
- Adding a job source or changing the import format → [ADR-0003](docs/adr/0003-job-provider-interface.md), [ADR-0004](docs/adr/0004-data-source-policy.md), [docs/import-schema.json](docs/import-schema.json)
- Domain vocabulary → [docs/GLOSSARY.md](docs/GLOSSARY.md)

## Architecture rules

Modular monolith, pragmatic hexagonal ([ADR-0001](docs/adr/0001-modular-monolith-pragmatic-hexagonal.md)).

```
backend/app/
  domain/           pure Python: entities, value objects, match_key(), score()
  application/      use cases + ports.py (Protocols for everything external)
  infrastructure/   providers/, database/, llm/ — adapters implementing ports
  api/              FastAPI routers + Pydantic DTOs
  main.py           composition root: wires adapters to use cases
frontend/src/
```

- Dependencies point inward: `api` and `infrastructure` → `application` → `domain`. `import-linter` enforces this. `domain` imports only the standard library; `backend/tests/test_architecture.py` enforces that.
- Ports exist only for I/O and real variation: `JobProvider`, `OfferRepository`, `Clock`, `OfferAnalyzer`. Everything else is a plain function or class.
- Wire dependencies by hand in `main.py` and FastAPI `Depends`.
- API DTOs are separate Pydantic models; domain entities stay framework-free.
- Scoring is deterministic: same offer + same profile + same `scoring_version` → same score and breakdown. LLM output is a separate annotation and never changes the score ([ADR-0006](docs/adr/0006-deterministic-scoring.md)).
- The app runs and every test passes with no network and no LLM key.

## Data sources: hard guardrail

Use only sources allowed by [ADR-0004](docs/adr/0004-data-source-policy.md): fixtures, user-supplied JSON imports (including exports produced through the official JJIT MCP connector in Claude.ai), the user's own e-mail alerts, and official APIs granted to us. Scraping and undocumented endpoints (e.g. `api.justjoin.it`) stay out of the codebase; a new source starts with a new ADR.

## Workflow

- Non-trivial work starts as a plan that names the current milestone in [docs/05-roadmap.md](docs/05-roadmap.md) and the docs it relies on. Application code follows acceptance of that plan.
- Read the ADRs for an area before proposing a change to it.
- Work test-first with the `tdd` skill (`.agents/skills/tdd`): each behaviour starts as a red test.
- One milestone slice = one branch = one PR. Conventional commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`).
- Create a commit or a push only when the user asks.
- A second agent reviews every PR with the `code-review` skill before the user merges. Agents take turns on a branch; one agent edits a given file at a time.
- A structural decision (new dependency, layer, source, or schema policy) gets a new ADR in `docs/adr/` following the existing format.
- Each rule or fact lives in one doc; other docs link to it. Business rules live only in `docs/07-domain-rules.md`. Each doc opens with one line saying what it covers and when to read it.
- Explain a bug with a failing check and a cause before changing code. Use the `systematic-debugging` skill when it is available.
- Secrets live in `.env` (git-ignored); every new setting gets a line in `.env.example`.
- Shared skills live in `.agents/skills/<name>/SKILL.md` with frontmatter `name` and `description`. Edit the skill body only under `.agents/skills/`. Grok Build loads that directory. Claude Code reads the same file when a skill is named.

## Definition of done

- Tests for the new behaviour exist and the full suite is green (backend and frontend).
- The test suite and linters for this change were run in this session, and their results were read, before the task is reported done.
- `ruff check`, `ruff format --check`, the type checker and `lint-imports` pass.
- If the API changed: `openapi.json` regenerated and committed, frontend types regenerated.
- Docs and ADRs affected by the change are updated in the same PR.
