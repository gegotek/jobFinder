# Spike S1: what the official JJIT connector really returns

- Status: done (2026-12-16)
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

Based on one raw search (10 of 309 offers), three raw `get_offer` results and an assisted export of 30 offers.

| # | Question | Answer | Impact on schema / docs |
|---|---|---|---|
| 1 | Parameters | `search_offers`: all optional, including `keyword`, `skill`, `city`, `experienceLevels`, `remoteWorkOptions`, `employmentTypes`, `minSalary` (PLN per month), `withSalary`, `page` (1–10). `get_offer`: `slug`. | None |
| 2 | Fields | Search: slug, title, company, url, cities, workplaceType, experienceLevel, workingTime, salaries, requiredSkills (names), publishedAt. `get_offer` adds niceToHaveSkills, skill levels, languages, expiredAt, isActive, companySize, hybridWorkSchedule and description. | `expires_at` added. The other extra fields are left out: no rule uses them. |
| 3 | Identity | `slug`, the same in both tools and in two exports made on different days. The URL carries a `utm_id` that changes between calls. | `external_id` = slug confirmed. Change detection ignores the URL's query string. |
| 4 | Salary | A list with one entry per contract type: `from`, `to`, `currency`, `unit`, `gross`. Seen: PLN, EUR, USD; hour, month, year. B2B is net, permanent is gross. A hidden salary is an entry with null amounts (8 of 10 raw offers). | Hidden salaries are kept and score neutrally. |
| 5 | Enumerations | Declared levels: intern, junior, mid, senior, manager, c_level; there is no lead, so "Lead …" offers come back as senior. Declared work modes: remote, hybrid, office, mobile. Contract type `any` is returned but not declared. Skills are free text (`C/C++`, `Amazon AWS`, `MS Azure`). | Explicit mapping in the import prompt; new skill aliases. |
| 6 | Description | Plain text. The connector cuts it at about 4000 characters and ends it with `...`. The 2000-character limit in our prompt cut 28 of 30 offers mid-sentence. | Prompt limit raised to 4000. |
| 7 | Paging | 10 per page, at most 10 pages, so 100 offers per search; `total` is returned. The test search matched 309. | Noted in the import procedure. |
| 8 | Transcription fidelity | The 30-offer export is valid against the schema, with no duplicates. The user compared 5 offers with the website and found no differences. An earlier 50-offer export was unusable: text before the JSON and fragments missing in several places, possibly lost while copying. | Export limited to 30 offers; stricter "JSON only" wording; copy with the button. |

Not verified:

- The raw form of a `manager` offer and of a non-empty `niceToHaveSkills`; both were seen only after Claude's conversion.

Verified on 2026-12-29:

The 2026-12-29 export used the revised prompt: 30 offers, valid, no duplicates. After conversion it showed `manager` → `lead` in 2 offers, nice-to-have skills in 4 offers, one yearly B2B PLN salary of 500–600k, and 9 of 30 descriptions cut at 4000 characters with `...`. It had no hidden salaries, because the minimum-salary filter leaves those offers out.

## Decision

- Assisted import is good enough as the M5 data source, at up to 30 offers per export and with schema validation on import.
- The schema gains one optional field, `expires_at`; `schema_version` stays `"1"` because existing files remain valid.
- The source's seniority still wins over the title. Filtering by `lead` therefore misses JJIT offers titled "Lead" but published as senior; the default profile accepts both levels, so their score is not affected.
- Rules changed: [07 §1](../07-domain-rules.md#1-normalization), [07 §3](../07-domain-rules.md#3-live-offers) and [07 §5](../07-domain-rules.md#5-scoring). The value mapping lives in the prompt in [jjit-mcp-import.md](../jjit-mcp-import.md).
