# ADR-0002: SQLite with SQLAlchemy 2.0 and Alembic

- Status: accepted
- Date: 2026-12-10

## Context

One user, local deployment, at most tens of thousands of offers. We need filtering, sorting and JSON-ish fields (skills, locations, raw payload), plus a path to PostgreSQL if JobFinder ever becomes multi-user (v3).

## Decision

- SQLite file database (`data/jobfinder.db`), WAL mode.
- SQLAlchemy 2.0 (typed ORM, `select()` style) behind the `OfferRepository` port.
- Alembic migrations from the first table.
- JSON columns for `skills`, `locations`, `salaries`, `raw`, `criteria`, `breakdown`; denormalized salary columns for indexed filtering.

## Consequences

- Zero-ops: no database server, trivial backup (copy one file), tests use in-memory SQLite.
- Single writer: fine for one user; a sync and a profile re-score must not overlap (serialized in the app).
- Skill filtering uses `json_each`; good enough for ~10k rows. If it gets slow, add an `offer_skills` table in a migration.
- Moving to PostgreSQL later means changing the URL and fixing SQLite-specific JSON queries in one repository class.

## Alternatives considered

- **PostgreSQL from day one**: more capable, but needs a server and Docker for every test run; not needed yet.
- **Raw SQL / SQLModel**: raw SQL loses typed mapping; SQLModel blurs the line between API DTOs and persistence models, which we keep separate.
- **Document store (TinyDB, JSON files)**: no real querying or migrations.
