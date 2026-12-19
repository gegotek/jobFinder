# ADR-0009: Import files are validated by Pydantic, checked against the schema in tests

- Status: accepted
- Date: 2026-12-18

## Context

[import-schema.json](../import-schema.json) is the contract for manual files, the sample file and assisted JJIT imports ([ADR-0004](0004-data-source-policy.md)). The Docker build context is `backend/`, so the schema file at the repository root is not in the image. Validating at runtime with `jsonschema` would mean copying that file into the image and keeping a second parser next to the Pydantic models the provider needs anyway.

## Decision

- The `mock` and `json` providers validate records with Pydantic models that live next to the provider.
- A dev-only contract test loads `docs/import-schema.json` with `jsonschema` and checks that the models accept and reject the same documents, including unknown fields, bad enums, numbers written as text, and datetimes without a timezone.
- `jsonschema` is a development dependency. The running app does not import it.
- A shape the schema allows can still fail the import when a stricter rule rejects it: URLs must be `http` or `https`, a title or company cannot be only spaces, and an amount cannot exceed 1 000 000 000. An unknown currency is the same kind of error. One such record fails the whole run before anything is written ([07 §3](../07-domain-rules.md#3-live-offers)).

## Consequences

- The image does not need the schema file. Mapping stays testable offline.
- A model that drifts from the schema fails the contract test.
- Format checks in that test (`date-time`, `uri`) use `jsonschema`'s non-GPL format extra.

## Alternatives considered

- **Validate with `jsonschema` at runtime** and ship the schema in the image: one parser, but the schema file becomes a deploy artifact and the provider still needs a mapping layer.
- **Trust Pydantic without a contract test**: the schema and the models would diverge with no failing check.
