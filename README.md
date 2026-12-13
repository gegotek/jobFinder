# JobFinder

Personal web app for finding and ranking IT job offers, starting with Just Join IT. It imports offers from permitted sources, normalizes and deduplicates them, and ranks them against your profile with a deterministic, explainable score.

**Status:** see the current milestone in the [roadmap](docs/05-roadmap.md).

## Documentation

Suggested reading order:

| Document | Contents |
|---|---|
| [Requirements](docs/01-requirements.md) | Goal, scope, acceptance examples |
| [Glossary](docs/GLOSSARY.md) | Domain terms |
| [Architecture](docs/02-architecture.md) | Layers, ports, flows, configuration, deployment |
| [Domain rules](docs/07-domain-rules.md) | Normalization, deduplication, search grouping, scoring: the only place business rules are written |
| [Data model](docs/03-data-model.md) | Domain entities and database tables |
| [API contract](docs/04-api-contract.md) | REST endpoints |
| [Testing strategy](docs/06-testing-strategy.md) | Test layers, doubles, key cases |
| [Roadmap](docs/05-roadmap.md) | Milestones M0–M7 and spike S1 |
| [ADRs](docs/adr/) | Architecture decisions and their reasons |
| [JJIT assisted import](docs/jjit-mcp-import.md), [import schema](docs/import-schema.json) | Getting real Just Join IT offers via the official connector |
| [Spikes](docs/spikes/) | Time-boxed investigations and their findings |

Agent instructions: [AGENTS.md](AGENTS.md) (shared), [CLAUDE.md](CLAUDE.md) (Claude Code).

Shared skills live in `.agents/skills/`. Grok Build loads that directory. Claude Code reads `.agents/skills/<name>/SKILL.md` when a skill is named.
