# ADR-0008: Frontend stack

- Status: accepted
- Date: 2026-12-10

## Context

A single-user dashboard: lists, filters, a detail view, a few forms. No SEO, no server rendering needs. The backend's OpenAPI schema should be the one source of truth for types.

## Decision

- Vite + React + TypeScript (strict) + Tailwind CSS.
- TanStack Query for server state (caching, refetch, mutations); local component state for the rest. No Redux.
- Filter state in URL search params, so views are bookmarkable and the back button works.
- API types generated from the committed `backend/openapi.json` with `openapi-typescript`; a thin typed `fetch` client.
- Testing: vitest + Testing Library + MSW; Playwright smoke E2E from M6.

## Consequences

- Small, standard stack that both agents know well.
- Type generation adds a step after API changes (part of the definition of done).
- No SSR; if JobFinder is ever hosted publicly, revisit.

## Alternatives considered

- **Next.js**: SSR/routing features we do not need, plus a second server runtime.
- **Server-rendered HTML (Jinja + htmx)**: less code, but the goal includes practising a React + TypeScript frontend.
