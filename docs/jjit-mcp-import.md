# Assisted import from Just Join IT via the official MCP connector

Why this route: see [ADR-0004](adr/0004-data-source-policy.md). The official JJIT connector only answers Claude's and ChatGPT's servers, so a person runs the search in Claude.ai and JobFinder imports the resulting file.

## Steps

1. In Claude.ai, enable the **Just Join IT** connector (from the connector directory, or as a custom connector with URL `https://mcp.justjoin.it/mcp`, no sign-in).
2. Start a new chat and paste the prompt below, adjusting the search criteria.
3. Save the JSON Claude returns, using the **Copy** button or a file download rather than selecting text, as `data/imports/jjit-YYYY-MM-DD.json` (`data/imports/` is git-ignored).
4. From `backend/`, validate it: `uv run jobfinder validate --file jjit-YYYY-MM-DD.json`. `--file` takes only the file name inside `data/imports/`. Fix any reported errors before importing. See [running the CLI](../README.md#cli).
5. Import it: `uv run jobfinder sync --provider json --file jjit-YYYY-MM-DD.json`, or use the Sync page in the dashboard. See [CLI](../README.md#cli) for which database each path writes.
6. Check the sync run. Status `failed` means no offers were stored; the errors name the records to fix before importing again.

Repeat whenever you want fresh offers. Re-imports update existing offers. An assisted search is a partial import, so offers missing from it are not deactivated; they stop being live on their published expiry date, or after `JOBFINDER_OFFER_TTL_DAYS` without appearing in any import ([07 §3](07-domain-rules.md#3-live-offers)).

## Prompt

```text
Use the Just Join IT connector to find currently active job offers matching:
- technologies: C++, Python
- experience: senior, lead/expert
- work: remote (also include hybrid in Warszawa)
- contract: B2B preferred, employment also OK
- minimum salary: 20 000 PLN per month

Search several pages (up to 30 offers). For every offer found, call get_offer to fetch its full details.

Return ONLY one JSON object in exactly this format. Write no text before or after it, including progress updates:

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
      "salaries": [{"contract": "b2b|employment|mandate|other", "min": <number or null>, "max": <number or null>, "currency": "<ISO code as published>", "period": "hour|month|year", "gross": <true|false>}],
      "published_at": "<publishedAt, else omit>",
      "expires_at": "<expiredAt, else omit>",
      "description": "<job description as plain text, copied verbatim, max 4000 characters>"
    }
  ]
}

Rules: copy values from the connector's results without guessing; omit a field you do not have; use "unknown" for seniority or work mode you cannot determine; one salary entry per contract type.

Map the connector's values like this:
- experienceLevel: intern, junior, mid, senior unchanged; manager -> lead; c_level or anything else -> unknown. Do not change it because of the title.
- workplaceType: remote, hybrid unchanged; office -> onsite; mobile or anything else -> unknown.
- contractType: b2b unchanged; permanent -> employment; mandate_contract -> mandate; any, contract, internship or anything else -> other.
- salary from/to -> min/max, unit -> period. Keep the published numbers and currency; do not convert. If from and to are null, keep the entry with null min and max.
- requiredSkills -> level "required"; niceToHaveSkills -> level "nice_to_have".
```

## Notes

- Keep one export to about 30 offers: an export of 50 came back as broken JSON ([spike S1](spikes/S1-jjit-mcp-output.md)). If the answer is cut off, ask for fewer.
- A minimum salary in the criteria leaves out offers that hide their salary. Remove that line to see them.
- The connector returns only offers active at query time, 10 per page and at most 10 pages per search. Narrow the criteria when a search has more than 100 results.
- Offers are stored locally for personal use only.
