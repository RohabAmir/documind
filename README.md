# DocuMind

**AI document intelligence for teams.** Upload documents, ask questions in plain English, and get
answers with citations back to the source. DocuMind is a multi-tenant SaaS built with FastAPI,
PostgreSQL + pgvector and Next.js.

> 🤖 This project is grown in public: [CommitPilot](https://github.com/RohabAmir/commit-pilot), an
> AI maintainer I built, ships one item from [`ROADMAP.md`](ROADMAP.md) per day as a tested pull
> request that auto-merges when CI passes. I design the architecture, write the roadmap and
> review the direction.

## Stack

| Layer | Tech |
|---|---|
| API | FastAPI, Pydantic v2, SQLAlchemy 2.0 |
| Data | PostgreSQL 16 + pgvector (SQLite for tests) |
| AI | Provider protocols for LLMs and embeddings (Claude, Voyage), RAG with citations |
| Web | Next.js (App Router), TypeScript, Vitest |
| Ops | Docker Compose, GitHub Actions CI, Ruff |

## Quick start

```bash
make install          # backend + frontend dependencies
make check            # lint + tests (the same gate CI uses)
make dev-backend      # http://localhost:8000/docs
make dev-frontend     # http://localhost:3000
# or everything, including Postgres:
docker compose up --build
```

## API (v1)

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/health` | Liveness and database check |
| POST / GET | `/api/v1/orgs` | Create / list organizations |
| GET | `/api/v1/orgs/{slug}` | Get an organization |
| POST / GET | `/api/v1/orgs/{slug}/documents` | Upload (.txt/.md/.csv/.html/.json) / list documents |
| GET / DELETE | `/api/v1/orgs/{slug}/documents/{id}` | Get / delete a document |
| GET | `/api/v1/orgs/{slug}/documents/{id}/chunks` | Retrieval chunks |

See [CONTRIBUTING.md](CONTRIBUTING.md) for the architecture and rules, and
[ROADMAP.md](ROADMAP.md) for what's next.
