# ADR-0005: Two-level deduplication (identity key + group key)

- Status: accepted, revised 2026-12-11 (design review: sorted title tokens, no stored canonical row, remote offers ignore cities, seniority resolved outside the hash); revised 2026-12-16 (grouping seniority is the level named in the title when the title names one, otherwise the offer's seniority)
- Date: 2026-12-10

## Context

Duplicates come in two kinds: the same record imported again from the same source, and the same job published in several sources (or reposted with a new id). Deduplication must be deterministic and explainable, and must work without an LLM.

The first version stored a canonical row (`canonical_id`), hashed seniority and cities into a fingerprint and kept title word order. A review found that:

- "C++ Technical Lead" and "Technical Lead C++" got different fingerprints, so our own sample data failed the acceptance example;
- an inactive canonical row hid its still-live duplicate from the default list;
- remote offers listing different cities, or one source missing seniority, never matched.

## Decision

1. **Identity**: `UNIQUE(source, external_id)`. A re-imported record updates its row; nothing new is created.
2. **Match key**: a hash of normalized company, **sorted** title tokens and location, where remote offers ignore their cities.
3. **Group key**: match key plus seniority, resolved outside the hash. The seniority used for grouping is the level named in the title when the title names one, otherwise the offer's own seniority. An offer whose grouping seniority is unknown joins the single known grouping seniority under its match key. The offer's own seniority, used to filter, score and display, is unchanged: a title starting with "Lead" that a board published as senior stays senior on the offer. A hash cannot express "equal when both are known" without breaking transitivity, hence this separate step.
4. **No stored canonical row.** The list shows one representative per group, chosen at query time. User state is stored per row; a group shows its most recently updated state.
5. No fuzzy matching (edit distance, embeddings) in the MVP.

Exact rules: [07 §2 Deduplication](../07-domain-rules.md#2-deduplication) and [07 §4 Groups in search](../07-domain-rules.md#4-groups-in-search).

## Consequences

- Predictable: two rows are duplicates exactly when their group keys match, and a test can show why.
- A row going inactive can never hide a live duplicate.
- Groups are not permanent: when a second known grouping seniority appears under a match key, offers with unknown grouping seniority leave the group. User state survives because it is stored per row.
- Two postings whose titles name different levels stay apart even when a board labels both with the same seniority. The same title published once as senior and once as lead still groups together.
- Remaining misses: different wording ("Tech Lead" vs "Technical Leader") stays separate. Fix by extending normalization (bump `MATCH_KEY_VERSION`, recompute), or later an optional similarity step that suggests links for the user to confirm.
- False merges are possible for one company with identically titled roles in one city (or two remote ones) at the same seniority; acceptable for a personal tool.
- Search uses a window function per query; fine at personal scale.

## Alternatives considered

- **Fuzzy / ML matching**: better recall, but non-deterministic thresholds and harder tests; postponed.
- **Identity only**: misses every cross-source duplicate.
- **Stored canonical row with reassignment on deactivation**: works, but adds state that must be kept consistent; query-time selection is simpler.
