# JobFinder

Personal web app for finding and ranking IT job offers, starting with Just Join IT. It imports offers from permitted sources, normalizes and deduplicates them, and ranks them against your profile with a deterministic, explainable score.

**Status:** planning complete, implementation starts at milestone M0.

## Documentation

| Document | Contents |
|---|---|
| [Requirements](docs/01-requirements.md) | Scope, MVP features, non-functional requirements |
| [Architecture](docs/02-architecture.md) | Layers, ports, flows, scoring model |
| [Data model](docs/03-data-model.md) | Domain entities, normalization, database schema |
| [API contract](docs/04-api-contract.md) | REST endpoints |
| [Roadmap](docs/05-roadmap.md) | Milestones M0–M7 |
| [Testing strategy](docs/06-testing-strategy.md) | Test layers and doubles |
| [ADRs](docs/adr/) | Architecture decisions |
| [Glossary](docs/GLOSSARY.md) | Domain terms |
| [JJIT assisted import](docs/jjit-mcp-import.md) | Getting real Just Join IT offers via the official connector |

Agent instructions: [AGENTS.md](AGENTS.md) (shared), [CLAUDE.md](CLAUDE.md) (Claude Code).

Shared skills live in `.agents/skills/`. Grok Build loads that directory. Claude Code reads `.agents/skills/<name>/SKILL.md` when a skill is named.
