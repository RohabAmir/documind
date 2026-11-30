# Contributing to DocuMind

These rules apply to every change, whether it comes from a human or from CommitPilot, the
automated maintainer that ships one roadmap item a day.

## Architecture

```
backend/app/
  api/routes/   HTTP layer only: parse input, call a service, map errors to status codes
  api/deps.py   shared dependencies (DB session, settings, current organization)
  services/     business logic; no FastAPI imports, so it can be unit-tested directly
  models/       SQLAlchemy 2.0 models (typed Mapped[...] columns)
  schemas/      Pydantic request/response models; never return ORM objects unvalidated
  llm/          provider protocols (LLM, embeddings) and their implementations
  core/         settings and cross-cutting concerns
frontend/
  app/          Next.js App Router pages
  lib/api.ts    the ONLY place that talks to the backend
```

## Rules

1. **Multi-tenancy is non-negotiable.** Every query for tenant data filters by `organization_id`.
   A resource that belongs to another organization returns 404, never 403.
2. **Every change ships with tests.** Backend: pytest in `backend/tests/`. Frontend: vitest next
   to the code (`*.test.ts`).
3. **Tests never touch the network.** Use `FakeLLMProvider` and fake embedders. Real vendor SDKs
   are only constructed from settings at runtime.
4. **Vendor code sits behind a protocol** in `app/llm/`, so routes and services never import a
   vendor SDK directly.
5. **Configuration comes from `Settings`** (`DOCUMIND_*` env vars). No hard-coded secrets or URLs.
6. **Keep changes small.** One roadmap item, or one slice of it, per pull request.
7. **`make check` must pass**: ruff lint and format, pytest, tsc, and vitest.
8. API routes are versioned under `/api/v1`.
9. New dependencies are pinned to an exact version in `requirements.txt` / `package.json`.
10. `.github/workflows/` is maintained by humans only.

## Commit messages

Use [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `test:`,
`perf:`, `refactor:`, `docs:`, `chore:`.
