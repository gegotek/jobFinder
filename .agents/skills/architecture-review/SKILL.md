---
name: architecture-review
description: Review a JobFinder design or change against the architecture docs and ADRs. Use when the user asks for an architecture review, a design check, or whether a change fits the modular monolith, ports, scoring, or data-source policy.
---

# Architecture Review

## Goal

Decide whether a proposal or a diff fits JobFinder's recorded architecture, and name any decision that still needs an ADR.

## Required context

- The current milestone in `docs/05-roadmap.md`
- `docs/02-architecture.md`
- Every ADR that covers the area under review (`docs/adr/`)
- The proposal, or the diff when the change already exists

## Procedure

1. Name the milestone and the decision under review.
2. Read `docs/02-architecture.md` and the ADRs for that area. Use the map in `AGENTS.md` to open any other doc the change touches.
3. Check dependency direction, which types are ports, scoring determinism, the data-source policy, and whether a new dependency, layer, source, or schema policy needs an ADR.
4. Split findings into guardrail breaches and trade-offs.

## Constraints

- Cite the doc or ADR. Leave its rules in that file.
- Treat a new source, layer, or dependency as accepted only after an ADR exists.
- Leave application code unchanged.

## Done when

- Each relevant ADR is cited, or marked not applicable with the reason.
- Each finding quotes the doc line it rests on.

## Output

### Verdict

Accept, or revise before implementation. One sentence.

### Findings

- **Guardrail** or **Trade-off**. Quote the doc (path and heading). State what to change.

### ADR

Name the ADR the change relies on, or the decision that still needs a new ADR.
