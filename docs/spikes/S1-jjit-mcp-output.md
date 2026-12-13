# Spike S1: what the official JJIT connector really returns

- Status: open
- Owner: user runs the prompts in Claude.ai; Claude Code analyzes and updates the docs
- Timebox: about 1 hour

## Why

[import-schema.json](../import-schema.json) and [jjit-mcp-import.md](../jjit-mcp-import.md) were designed without seeing a single real response from the connector. The domain model becomes code in M1, so wrong assumptions are cheapest to fix before then. The connector only answers Claude's and ChatGPT's servers ([ADR-0004](../adr/0004-data-source-policy.md)), so this has to be done by a person in Claude.ai.

## Questions to answer

1. What input parameters do `search_offers` and `get_offer` accept (names, types, allowed values)?
2. Which fields does a search result have, and which does `get_offer` add?
3. What identifies an offer (slug, id, URL)? Is it stable between searches?
4. How is salary represented: per contract type? gross or net? currency and period? ranges or single values? missing salary?
5. Which values appear for experience level, work mode, locations and skills (with required / nice-to-have)?
6. How is the description returned (HTML, Markdown, plain text) and how long is it?
7. How does paging work (10 per page, total count)? How many offers does one realistic search return?
8. Does Claude transcribe ~30 offers into our import format faithfully, or does it truncate, guess or invent values?

## Steps

Save every output under `data/imports/spike-s1/` (git-ignored: it holds real third-party data, which stays local).

1. In Claude.ai enable the Just Join IT connector and start a new chat.
2. Run **Prompt A** and save the answer as `tools.md`.
3. In the same chat run **Prompt B** and save the answer as `raw-search.json` and `raw-offers.json`.
4. In a **new** chat run the import prompt from [jjit-mcp-import.md](../jjit-mcp-import.md) with up to 30 offers and save the answer as `import.json`.
5. Fidelity check: pick 5 offers from `import.json`, open their URLs on justjoin.it and compare title, company, salary, seniority, work mode and the required skills. Note every difference in `fidelity.md`.
6. Tell Claude Code that the spike data is ready. It will compare the files with the schema, answer the questions below and update the schema, sample data, import prompt and normalization rules.

### Prompt A: tool definitions

```text
List the tools of the Just Join IT connector. For each tool give its name, description and the complete input schema exactly as declared (every parameter, type, allowed values, defaults). Do not call any tool. Output Markdown.
```

### Prompt B: raw responses

```text
Call search_offers once with: technology C++, remote work allowed, experience senior. Return the complete tool result verbatim as JSON, without summarizing or omitting fields.
Then call get_offer for the first 3 offers from that result and return each complete tool result verbatim as JSON.
Output two code blocks: first the search result, then a JSON array with the 3 get_offer results.
```

## Findings

_To be filled in after the run._

| # | Question | Answer | Impact on schema / docs |
|---|---|---|---|
| 1 | Parameters | | |
| 2 | Fields | | |
| 3 | Identity | | |
| 4 | Salary | | |
| 5 | Enumerations | | |
| 6 | Description | | |
| 7 | Paging | | |
| 8 | Transcription fidelity | | |

## Decision

_To be filled in: schema changes, normalization changes, and whether assisted import is good enough as the M5 data source._
