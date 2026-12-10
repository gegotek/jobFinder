# ADR-0005: Two-level deduplication (identity key + fingerprint)

- Status: accepted
- Date: 2026-12-10

## Context

Duplicates come in two kinds: the same record imported again from the same source, and the same job published in several sources (or reposted with a new id). Deduplication must be deterministic and explainable, and must work without an LLM.

## Decision

1. **Identity**: `UNIQUE(source, external_id)`. A re-imported record updates its row (`last_seen_at`, changed fields); nothing new is created.
2. **Fingerprint**: `sha1(FINGERPRINT_VERSION | company_norm | title_norm | sorted(locations) | seniority)`, normalization rules in [03-data-model.md](../03-data-model.md#fingerprint-adr-0005). Rows sharing a fingerprint form a group; the first stored is canonical, the others get `canonical_id`.
3. Lists show canonical offers by default; the detail view lists duplicates. User state attaches to the canonical offer.
4. No fuzzy matching (edit distance, embeddings) in the MVP.

## Consequences

- Predictable: two offers are duplicates exactly when their fingerprints match, and a test can show why.
- Misses: titles phrased differently ("C++ Tech Lead" vs "Technical Leader C++") stay separate. Accepted for v1; the fix is better normalization rules (bump `FINGERPRINT_VERSION`, recompute), or later an optional similarity step that suggests links for the user to confirm.
- False merges are possible for one company hiring several people into an identically titled role in the same city; acceptable, since they really are the same posting for the user's purposes.
- If the canonical row disappears from its source, it stays canonical (inactive) as long as the group exists; recomputing canonicals is a one-off command, not automatic.

## Alternatives considered

- **Fuzzy / ML matching**: better recall, but non-deterministic thresholds and harder tests; postponed.
- **Identity only**: misses every cross-source duplicate.
