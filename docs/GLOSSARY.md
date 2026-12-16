# Glossary

Domain terms as used in code, docs and conversations. Exact rules behind them: [07-domain-rules.md](07-domain-rules.md).

**Data in**

| Term | Meaning |
|---|---|
| **Source** | Where an offer was published: `jjit_mcp`, `sample`, later `jjit_email`. Stored as `offers.source`. |
| **Provider** | How offers arrive: an adapter implementing the `JobProvider` port (`mock`, `json`). One provider can deliver several sources. |
| **Snapshot provider** | Each sync returns the full current state of its sources, so a missing offer is deactivated. Opposite: **partial provider** (e.g. one assisted search), whose offers expire instead. |
| **Assisted import** | Getting real JJIT offers by asking Claude.ai, with the official JJIT connector, for a file matching `import-schema.json`, then importing it with the `json` provider. |
| **Sync run** | One execution of a provider, with counts and per-record errors. |
| **Raw offer** | A record exactly as received, kept in `offers.raw`. |
| **Job offer** | The normalized entity `JobOffer`; one row in `offers`, identified by `(source, external_id)`. |
| **Live offer** | Not deactivated and not expired. A group is live if any of its rows is. |

**Deduplication**

| Term | Meaning |
|---|---|
| **Match key** | Hash of normalized company, sorted title tokens and location (ignored for remote offers). |
| **Grouping seniority** | The level used to build a group: the level named in the title when the title names one, otherwise the offer's own seniority. Filtering, scoring and display keep the offer's own seniority. |
| **Group** | Rows sharing a `group_key` (match key + group seniority resolved from grouping seniorities): "the same job". |
| **Representative** | The row shown for a group, chosen at query time: live first, then highest score, then most recently seen. The other rows are its **duplicates**. |

**Ranking and tracking**

| Term | Meaning |
|---|---|
| **Profile** | The user's matching criteria and weights. Exactly one is active. |
| **Score** | 0–100 match of an offer against the active profile, with a **breakdown** per criterion. A group's score is the highest among its live rows (all rows if none is live). |
| **Criterion** | One scored dimension: technology, role_seniority, salary, work_mode, location. An excluded offer has a single breakdown criterion, `exclusion`, instead of those five. |
| **Exclusion** | A profile rule that forces score 0: an excluded company, compared with `company_norm`, or an excluded title keyword matched as a whole phrase. The breakdown is one entry, criterion `exclusion`, points 0, max 0, reason starting with `excluded`. |
| **Offer state** | The user's status for a job (saved, applied, rejected, hidden) and a note. Stored per row; a group shows its latest. |
| **Saved jobs** | Groups with status saved or applied. |
| **Analysis** | Optional LLM annotation of an offer (M7); never changes the score. |
