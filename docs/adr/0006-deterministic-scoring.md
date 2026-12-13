# ADR-0006: Deterministic, rule-based scoring with breakdown

- Status: accepted, revised 2026-12-13 (design reviews: neutral location for remote offers, explicit contract rule for salary, technology measures coverage of the offer's requirements)
- Date: 2026-12-10

## Context

Ranking is the core value. The user must trust it, tune it and understand each result. No LLM may be required at runtime.

## Decision

- `score(offer, profile)` is a pure domain function returning a total 0–100 and a per-criterion breakdown with reasons, stored in `offer_scores.breakdown` and shown in the UI.
- Five weighted criteria: technology, role + seniority, salary, work mode, location. Weights live in the profile and are editable.
- Exclusions (company, title keyword) force 0.
- Missing data scores neutrally, so incomplete offers are neither buried nor promoted.
- Rules are versioned (`SCORING_VERSION`); stale scores are recomputed at startup.
- LLM analysis (M7) is stored separately and never changes the score.

Exact rules and default weights: [07 §5 Scoring](../07-domain-rules.md#5-scoring).

Design choices made in reviews:

- **Technology** primarily measures how much of the offer's *required* skills the user has. The first version measured how many of the user's skills the offer mentions, which ranked offers demanding many unknown skills as high as simple matches.
- **Remoteness** is scored once, under work mode; location is neutral for remote offers.
- **Salary** follows the profile's contract preference and compares employment gross 1:1 with B2B net. This deliberately ignores the real tax difference to keep the rule simple and visible; the breakdown names the salary used.

## Consequences

- Same input → same output; every rule is unit-testable; the user sees why an offer ranks where it does.
- Keyword rules miss nuance (e.g. requirements buried in the description). That is the job of the optional LLM annotation shown next to the score.
- Weight tuning is manual, which suits a personal tool.

## Alternatives considered

- **LLM scoring**: richer, but non-deterministic, costly, needs a key and network; rejected for the core.
- **Learning-to-rank from user feedback**: interesting later (statuses provide labels), but needs data we do not have yet.
