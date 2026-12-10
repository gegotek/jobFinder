# ADR-0007: Optional LLM analysis behind a port

- Status: accepted (implementation in M7)
- Date: 2026-12-10

## Context

An LLM can summarize descriptions, surface hidden requirements and compare an offer with the user's CV. It must stay optional: no key, no network, the app still works fully.

## Decision

- Port `OfferAnalyzer.analyze(offer, profile) -> Analysis` in `application/ports.py`.
- Default adapter `NullAnalyzer` returns "analysis disabled". The Claude adapter (Anthropic SDK, latest Claude model, configurable) is enabled only when `JOBFINDER_LLM_ENABLED=true` and `ANTHROPIC_API_KEY` is set.
- Analysis runs on demand per offer (button in the detail view), never during sync, so cost stays bounded.
- Results are cached in `offer_analyses` keyed by `(offer_id, profile_id, model, prompt_version)`.
- Output is structured JSON validated with Pydantic; a validation failure is shown as an error, not stored.
- Analysis is displayed next to the deterministic score and never modifies it ([ADR-0006](0006-deterministic-scoring.md)).
- Tests use `FakeAnalyzer`; one adapter test runs against recorded responses.

## Consequences

- Zero LLM dependency by default; cost only when the user asks.
- Prompt changes require bumping `prompt_version`, which invalidates the cache.
- Offer text is sent to a third party only on explicit user action.
