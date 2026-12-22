# ADR-0010: Frontend routing

- Status: accepted
- Date: 2026-12-21

## Context

M4 adds several pages (Offers, Saved, Profile, Sync) and keeps filters in the URL so a view is bookmarkable and the back button works ([ADR-0008](0008-frontend-stack.md)). The dashboard is a client-side SPA served by Vite. A router has to map paths to pages, read and write search params, and keep history in sync with those params.

## Decision

- Use `react-router` in declarative mode: `BrowserRouter`, `Routes`, `Route`, `NavLink`, `Link` and `useSearchParams`.
- The Offers page (and later Saved) stores filters in the query string. Param names match the API. Default values stay out of the URL.
- Unknown paths render a not-found message inside the same app shell.

## Consequences

- One well-known library covers routing, links and search params.
- Adding `react-router` is a new runtime dependency; Docker and local installs need `npm install` / `npm ci` after this change.
- Tests render the app with `BrowserRouter` so back/forward and the address bar match production.

## Alternatives considered

- **A hand-written History API wrapper**: fewer dependencies, but we would reimplement path matching, link clicks, search-param updates and history. Not worth it for four pages.
- **Hash routing**: avoids server fallbacks, but produces uglier URLs and is unnecessary while Vite serves `index.html` for client routes.
