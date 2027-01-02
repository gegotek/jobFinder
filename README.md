# JobFinder

Personal web app for finding and ranking IT job offers, starting with Just Join IT. It imports offers from permitted sources, normalizes and deduplicates them, and ranks them against your profile with a deterministic, explainable score.

**Status:** see the current milestone in the [roadmap](docs/05-roadmap.md).

## Run

```bash
docker compose up --build
```

The API is at <http://127.0.0.1:8000/api/v1/health>. Interactive docs are at <http://127.0.0.1:8000/docs>. The UI is at <http://127.0.0.1:5173> and calls the API through the Vite proxy. Published ports are bound to `127.0.0.1` only. The SQLite file will live on the `jobfinder-data` volume (`/data/jobfinder.db` in the backend container). The API migrates the database and refreshes outdated scores at startup, so a CLI run is not required first.

To override settings, copy `.env.example` to `.env` in the repository root. The file is optional. Compose passes its settings to the backend, except the database, import and sample paths, which are fixed inside the container. Without Docker, from `backend/`:

```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

From `frontend/`: `npm run dev`. It proxies `/api` to `http://127.0.0.1:8000`.

## Dashboard

- **Offers** lists ranked jobs, with filters and sort kept in the URL. Opening an offer shows the score breakdown, duplicates, status and note.
- **Saved** lists offers marked saved or applied, including expired ones.
- **Profile** edits skills, roles, salary, contract, locations, exclusions and weights. Saving re-scores every offer.
- **Sync** runs an import (`mock` sample data or a `json` file in the import directory) and shows the run history.

Rebuild the Docker images after a dependency change: `docker compose up --build`.

Regenerate the committed OpenAPI contract and the frontend types after an API change:

```bash
cd backend && uv run python -c "import json; from app.main import create_app; print(json.dumps(create_app().openapi(), indent=2, ensure_ascii=False))" > openapi.json
cd ../frontend && npm run generate:api
```

## CLI

From `backend/`, after `uv sync`:

```bash
uv run jobfinder sync --provider mock
uv run jobfinder validate --file jobs.json
uv run jobfinder sync --provider json --file jobs.json
uv run jobfinder rescore
uv run jobfinder rekey
```

`validate` checks a JSON file in the import directory and lists any errors. `sync` reads the sample file or a JSON file, saves offers, groups them and scores them. The second `mock` sync reports `created=0`. `rescore` recomputes scores after a profile change. `rekey` recomputes deduplication keys.

`--file` takes only the file name inside `data/imports/`, for example `jobs.json`. Without Docker, the CLI and the API started from `backend/` share `data/jobfinder.db`. Docker uses the `jobfinder-data` volume, so a CLI import does not show up in the Docker dashboard; import through the Sync page. `JOBFINDER_DB_URL` overrides both, so unset it after using a test database.

Exit code 0 means success, 1 means failure (including validation errors), and 2 means the arguments were rejected. Both `validate` and JSON `sync` reject paths that escape the import directory, including through a symlink.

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
