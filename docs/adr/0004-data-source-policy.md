# ADR-0004: Data source policy

- Status: accepted
- Date: 2026-12-10

## Context

The first target is Just Join IT (JJIT). Facts as of 2026-12-10:

- JJIT publishes no public API for third-party applications. The endpoints its website calls (`api.justjoin.it/...`) are undocumented, and using them would mean relying on access we have no permission for.
- JJIT runs an **official MCP connector** at `https://mcp.justjoin.it/mcp` with read-only tools `search_offers` and `get_offer`, no sign-in needed. Its page states: *"The address of the connector answers only the servers of these assistants, so a tool that runs on your own computer cannot connect to it."* (the assistants being Claude and ChatGPT). So JobFinder, and Claude Code running locally, cannot call it.
- JJIT sends job alert e-mails to users who subscribe to them.

The constraint for this project: do not assume unofficial API access is permitted.

## Decision

Allowed sources, in order of preference:

1. **Official programmatic access** granted by JJIT (to be asked at team@justjoin.it). None yet.
2. **Assisted import via the official MCP connector**: the user asks Claude.ai (with the JJIT connector enabled) to search offers and output a JSON file valid against [import-schema.json](../import-schema.json), then imports it with the `json` provider; the offers carry `source: "jjit_mcp"`. Procedure: [jjit-mcp-import.md](../jjit-mcp-import.md).
3. **The user's own JJIT alert e-mails**, read over IMAP from the user's mailbox (allowed, not planned; building it needs its own ADR).
4. **Manual JSON imports** and **fixtures** for development.

Out of scope: scraping justjoin.it pages, calling undocumented endpoints, and circumventing the MCP connector's client restriction. Changing this requires a new ADR with the source's terms quoted.

Data handling: imported offers are stored locally for personal use only and are never republished.

## Consequences

- The core never depends on JJIT being reachable; MVP runs entirely on fixtures and JSON.
- Real data arrives with manual effort (an assisted import takes minutes). Automatic refresh (M6) waits for a source that allows it.
- The JSON import schema is a key contract; it serves both manual files and assisted imports.

## Alternatives considered

- **Scraping / undocumented API**: fastest to real data, but unpermitted and brittle; rejected.
- **Running our own MCP client against mcp.justjoin.it**: the publisher states it only answers the assistants' servers; rejected.
