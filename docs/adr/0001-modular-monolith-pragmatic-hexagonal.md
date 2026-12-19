# ADR-0001: Modular monolith with a pragmatic hexagonal core

- Status: accepted
- Date: 2026-12-10

## Context

JobFinder is a single-user, local app built by one developer with AI agents. It must support several job sources, an optional LLM, and full testability with mocks. Microservices are ruled out. Two agents (Claude Code, Cursor/Grok) work on it, so the layout must be obvious and the boundaries enforceable.

## Decision

- One backend process (FastAPI) and one SPA, in one repository.
- Layers `domain` → `application` → `infrastructure` / `api`, dependencies pointing inward.
- Ports (`typing.Protocol`) only for I/O and real variation: `JobProvider`, `OfferRepository`, `Clock`, `OfferAnalyzer`.
- No DI framework, CQRS, event bus or plugin system; wiring by hand in `composition.py`, which `main.py` and `cli.py` call.
- `import-linter` enforces the dependency rule in CI.

## Consequences

- Easy to test: use cases run against fakes; the domain has no framework imports.
- Adding a source means adding a provider file; the core stays unchanged.
- Less abstraction than "pure" hexagonal: e.g. search queries are built directly in the SQLAlchemy repository, not via a generic specification layer. Accepted for simplicity.
- If parts ever need separate scaling (unlikely), the layer boundaries are the seams to split along.

## Alternatives considered

- **Plain layered FastAPI app (routers → services → ORM)**: fastest start, but external sources and the LLM end up coupled to the ORM and harder to fake.
- **Full hexagonal / clean architecture with DI container**: more ceremony than a personal app justifies (violates KISS/YAGNI).
- **Microservices**: excluded by constraint; no benefit at this scale.
