# ADR-0006: Deterministic, rule-based scoring with breakdown

- Status: accepted
- Date: 2026-12-10

## Context

Ranking is the core value. The user must trust it, tune it and understand each result. No LLM may be required at runtime.

## Decision

- `score(offer, profile) -> ScoreResult` is a pure domain function.
- Five weighted criteria: technology 35, role + seniority 25, salary 20, work mode 15, location 5 (defaults; editable in the profile, must sum to 100). Rules in [02-architecture.md](../02-architecture.md#scoring-model).
- Each criterion returns points, max and a human-readable reason; the breakdown is stored in `offer_scores.breakdown` and shown in the UI.
- Exclusions (company, title keyword) force 0 with reason `excluded`.
- Missing data scores neutrally (e.g. no salary → half the salary points), so offers without salary are neither buried nor promoted.
- `SCORING_VERSION` is bumped on any rule change; stale scores are recomputed at startup.
- LLM analysis (M7) is stored separately and never changes the score.

## Consequences

- Same input → same output; every rule is unit-testable; users can see why an offer ranks where it does.
- Simple keyword rules miss nuance (e.g. requirements buried in the description). This is the job of the optional LLM annotation, presented next to the score.
- Weight tuning is manual; that is a feature for a personal tool.

## Alternatives considered

- **LLM scoring**: richer, but non-deterministic, costly, needs a key and network; rejected for the core.
- **Learning-to-rank from user feedback**: interesting later (statuses provide labels), but needs data we do not have yet.
