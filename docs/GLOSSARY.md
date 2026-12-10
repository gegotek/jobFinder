# Glossary

| Term | Meaning |
|---|---|
| **Source** | Where offers come from (`mock`, `json`, `jjit_mcp`, later `jjit_email`). Stored as `offers.source`. |
| **Provider** | Adapter implementing the `JobProvider` port for one source: `fetch()` raw records, `normalize()` them. |
| **Raw offer** | A source record exactly as received, kept in `offers.raw`. |
| **Job offer** | The normalized domain entity `JobOffer`; one row in `offers`. |
| **External id** | The offer's id within its source. `(source, external_id)` identifies a row. |
| **Fingerprint** | Deterministic hash of normalized company, title, locations and seniority; equal fingerprints mean "the same job". |
| **Canonical offer** | The row shown for a job; other rows with the same fingerprint are its **duplicates** (`canonical_id` set). |
| **Sync run** | One execution of a provider's import, with counts and per-record errors. |
| **Active offer** | An offer returned by the latest sync of its source; others are inactive (kept, hidden by default). |
| **Profile** | The user's matching criteria and weights. Exactly one is active. |
| **Score** | 0–100 match of an offer against the active profile, with a **breakdown** per criterion. Deterministic and versioned (`scoring_version`). |
| **Criterion** | One scored dimension: technology, role_seniority, salary, work_mode, location. |
| **Exclusion** | A profile rule (company, keyword) that forces score 0. |
| **Offer state** | User's status for an offer: saved, applied, rejected, hidden, plus a note. |
| **Saved jobs** | Offers with status saved or applied. |
| **Assisted import** | Getting real JJIT offers by asking Claude.ai, with the official JJIT connector, to produce a file matching `import-schema.json`, then importing it. |
| **Analysis** | Optional LLM annotation of an offer (M7); never changes the score. |
