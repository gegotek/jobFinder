# Assisted import from Just Join IT via the official MCP connector

Why this route: see [ADR-0004](adr/0004-data-source-policy.md). The official JJIT connector only answers Claude's and ChatGPT's servers, so a person runs the search in Claude.ai and JobFinder imports the resulting file.

## Steps

1. In Claude.ai, enable the **Just Join IT** connector (from the connector directory, or as a custom connector with URL `https://mcp.justjoin.it/mcp`, no sign-in).
2. Start a new chat and paste the prompt below, adjusting the search criteria.
3. Save the JSON Claude returns as `data/imports/jjit-YYYY-MM-DD.json` (`data/imports/` is git-ignored).
4. Import it: `jobfinder sync --provider json --file jjit-YYYY-MM-DD.json`, or use the Sync page in the dashboard.
5. Check the sync run: per-record errors point at fields Claude filled incorrectly.

Repeat whenever you want fresh offers. Re-imports update existing offers. An assisted search is a partial import, so offers missing from it are not deactivated; they stop being live after `JOBFINDER_OFFER_TTL_DAYS` without appearing in any import ([07 §3](07-domain-rules.md#3-live-offers)).

## Prompt

```text
Use the Just Join IT connector to find currently active job offers matching:
- technologies: C++, Python
- experience: senior, lead/expert
- work: remote (also include hybrid in Warszawa)
- contract: B2B preferred, employment also OK
- minimum salary: 20 000 PLN per month

Search several pages (up to 50 offers). For every offer found, call get_offer to fetch its full details.

Return ONLY one JSON object, no commentary, in exactly this format:

{
  "schema_version": "1",
  "source": "jjit_mcp",
  "exported_at": "<current ISO-8601 UTC time>",
  "offers": [
    {
      "external_id": "<offer slug from the offer URL>",
      "url": "<offer URL on justjoin.it>",
      "title": "<title as published>",
      "company": "<company name>",
      "seniority": "intern|junior|mid|senior|lead|principal|unknown",
      "work_mode": "remote|hybrid|onsite|unknown",
      "locations": ["<city>", "..."],
      "skills": [{"name": "<skill>", "level": "required|nice_to_have"}],
      "salaries": [{"contract": "b2b|employment|mandate|other", "min": <number or null>, "max": <number or null>, "currency": "PLN", "period": "hour|month|year", "gross": <true|false>}],
      "published_at": "<ISO-8601 if available, else omit>",
      "description": "<job description as plain text, max 2000 characters>"
    }
  ]
}

Rules: copy values from the connector's results without guessing; omit a field you do not have; use "unknown" for seniority or work mode you cannot determine; one salary entry per contract type.
```

## Notes

- The connector returns only offers active at query time, and up to 10 per page.
- Validate a file before importing with `jobfinder validate --file <name>` (M5); the importer validates too.
- Offers are stored locally for personal use only.
