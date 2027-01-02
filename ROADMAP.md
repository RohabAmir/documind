# DocuMind Roadmap

CommitPilot works through this list top to bottom, one item (or one slice of an item) per day,
and ticks items off as their pull requests merge. Humans can reorder, add or remove items at any
time.

## Phase 0: Foundation ✅
- [x] FastAPI backend with organizations (tenants) and document upload
- [x] Paragraph-aware text chunking with overlap
- [x] LLM provider protocol with a fake provider for tests
- [x] Next.js frontend with a typed API client
- [x] Docker Compose (Postgres + pgvector), CI, Makefile

## Phase 1: Solid backend core
- [x] Add a request ID middleware that sets an `X-Request-ID` response header (reusing the incoming one if present)
- [x] Add structured JSON logging configured from settings (`DOCUMIND_LOG_LEVEL`)
- [x] Add a global exception handler that returns a consistent `{"error": {"code", "message", "request_id"}}` body
- [x] Add pagination (`limit`, `offset`, `total`) to the list documents endpoint
- [x] Add pagination to the list organizations endpoint
- [x] Add `PATCH /orgs/{slug}` to rename an organization
- [x] Add `PATCH /documents/{id}` to rename a document's title
- [x] Add a `search` query parameter that filters documents by title (case-insensitive)
- [x] Add a `sort` query parameter to list documents (`created_at`, `title`, `size_bytes`; asc/desc)
- [x] Store a SHA-256 content hash on documents and reject duplicate uploads within an organization (409)
- [x] Store the character count and the chunk count on the document row at ingestion time
- [x] Add `GET /orgs/{slug}/stats` returning the document count, total bytes and total chunks
- [x] Add a `/api/v1/version` endpoint that returns the app version and git SHA (from settings)
- [x] Add a readiness endpoint `/api/v1/ready` separate from liveness `/api/v1/health`
- [ ] Add Alembic with an initial migration matching the current models
- [ ] Replace `create_all` on startup with a documented `alembic upgrade head` step
- [x] Add a settings validation test: production must not use SQLite
- [x] Add CSV ingestion (each row rendered as `column: value` lines)
- [x] Add HTML ingestion (strip tags and scripts, keep the text)
- [ ] Add PDF ingestion behind a `DocumentParser` protocol (one parser per content type)
- [ ] Add DOCX ingestion using the parser registry
- [x] Add JSON ingestion that flattens nested keys into readable text
- [x] Return per-file validation errors with a machine-readable code (`unsupported_type`, `too_large`, `empty`)

## Phase 2: Authentication and multi-tenancy
- [ ] Add a `User` model (email, hashed password, created_at) with Argon2 or bcrypt hashing
- [ ] Add `POST /auth/register` with email validation and password strength rules
- [ ] Add `POST /auth/login` that issues a short-lived JWT access token
- [ ] Add refresh tokens with rotation and revocation
- [ ] Add a `get_current_user` dependency and protect the organization routes
- [ ] Add a `Membership` model (user, organization, role: owner/admin/member)
- [ ] Make the organization creator its owner automatically
- [ ] Enforce role-based permissions: only owners/admins can delete documents
- [ ] Add endpoints to invite a member by email (pending invitation tokens)
- [ ] Add endpoints to accept an invitation and to list or remove members
- [ ] Add API keys per organization (hashed at rest, shown once, with a prefix for lookup)
- [ ] Allow authenticating with `Authorization: Bearer dm_...` API keys as well as JWTs
- [ ] Add API key revocation and a `last_used_at` timestamp
- [ ] Add rate limiting per API key (token bucket, in-memory implementation behind a protocol)
- [ ] Add an audit log model recording who did what (create/delete document, invite member)
- [ ] Add `GET /orgs/{slug}/audit-log` with pagination (admins only)

## Phase 3: Retrieval (RAG core)
- [x] Add an `EmbeddingProvider` protocol and a deterministic hashing embedder for tests
- [x] Add a `VectorStore` protocol with an in-memory cosine-similarity implementation
- [x] Add an indexing service that embeds a document's chunks in one batch into a `VectorStore`
  - [ ] Call the indexer from document ingestion once a persistent vector store exists
  - [x] Remove a document's vectors when the document is deleted
- [ ] Add `POST /orgs/{slug}/search` for semantic search returning the top-k chunks with scores
  - [x] Add a `semantic_search` service that embeds the query and returns the top-k hits from a VectorStore
  - [x] Add the search route, scoped to the organization (unknown orgs return 404)
  - [x] Drop hits that belong to other organizations (and hits for deleted documents)
  - [x] Map the remaining hits to their `DocumentChunk` rows (chunk id and content)
  - [x] Filter inside the VectorStore so other organizations' hits cannot starve the top-k results
- [ ] Add a pgvector-backed `VectorStore` implementation (used when the database is Postgres)
- [ ] Add a Voyage AI embedding provider selected by settings (no network in tests)
- [x] Add BM25 keyword search over chunks
- [ ] Add hybrid search combining vector and keyword results with reciprocal rank fusion
  - [x] Add a pure reciprocal rank fusion function over ranked key lists
  - [x] Run vector and keyword retrieval over the same chunks and fuse their rankings
  - [ ] Expose the fused results through the semantic search endpoint
    - [x] Let `hybrid_search` take a `key_filter` applied to both retrievers before fusion (tenant-safe)
    - [x] Build a per-organization BM25 index from live chunks and call the fused search from a service function
    - [x] Route the search endpoint through the fused search (or a `mode` parameter)
- [ ] Add metadata filters to search (document IDs, created date range)
- [ ] Add a `min_score` threshold and deduplicate near-identical chunks in results
- [ ] Move ingestion to a background task and expose the document `status` (processing/ready/failed)
- [ ] Add a re-index endpoint that re-chunks and re-embeds one document

## Phase 4: AI question answering
- [ ] Add an Anthropic `LLMProvider` implementation configured from settings
- [ ] Add a prompt-builder service that packs retrieved chunks into a context with numbered sources
- [ ] Add `POST /orgs/{slug}/ask` returning an answer plus citations (document ID, chunk ID, quote)
- [ ] Validate citations: drop any that do not reference a retrieved chunk
- [ ] Answer "I don't know" when retrieval finds nothing above the threshold
- [ ] Add streaming answers over Server-Sent Events (`/ask/stream`)
- [ ] Add a `Conversation` and `Message` model for multi-turn chat
- [ ] Add a conversations API (create, list, get with messages, delete)
- [ ] Rewrite follow-up questions into standalone queries before retrieval
- [ ] Record token usage per answer (input/output tokens, model)
- [ ] Add AI-generated document summaries at ingestion time
- [ ] Add AI-suggested tags per document
- [ ] Add a question-suggestion endpoint ("questions you can ask about this document")
- [ ] Add prompt-injection hardening: mark retrieved text as untrusted data in the system prompt
- [ ] Add an answer-feedback endpoint (thumbs up/down with an optional comment)

## Phase 5: Frontend product
- [ ] Add a shared layout with a top navigation bar and an active-link state
- [ ] Add a create-organization form on the dashboard with inline validation errors
- [ ] Add an organization page listing documents with size and created date
- [ ] Add drag-and-drop document upload with a progress state
- [ ] Add delete-document with a confirmation dialog
- [ ] Add a document detail page showing its chunks
- [ ] Add a search page with result snippets and scores
- [ ] Add the chat page: ask a question, render the answer with clickable citations
- [ ] Render streaming answers token by token
- [ ] Add a conversation history sidebar
- [ ] Add login and register pages, storing the token securely
- [ ] Add route protection that redirects to login when unauthenticated
- [ ] Add a members management page (invite, change role, remove)
- [ ] Add an API keys page (create, copy-once, revoke)
- [ ] Add toast notifications for success and error states
- [ ] Add empty states and loading skeletons across pages
- [ ] Add a dark/light theme toggle that respects the system preference
- [ ] Add ESLint with the Next.js config (a human then adds it to CI)
- [ ] Add React Testing Library component tests for the upload form and chat view

## Phase 6: SaaS features
- [ ] Add plans (free/pro/enterprise) with limits on documents and questions per month
- [ ] Enforce plan limits with clear 402 errors
- [ ] Add a usage metering service aggregating questions and tokens per organization per day
- [ ] Add a `GET /orgs/{slug}/usage` endpoint and a usage chart in the frontend
- [ ] Add a billing provider protocol with a Stripe implementation (checkout + webhook)
- [ ] Verify Stripe webhook signatures and update the organization plan
- [ ] Add outbound webhooks: notify customers when a document finishes processing
- [ ] Sign outbound webhooks with HMAC and add retries with backoff
- [ ] Add an admin analytics endpoint (top questions, unanswered questions, feedback ratio)
- [ ] Add a data export endpoint (an organization's documents and conversations as JSON)
- [ ] Add organization deletion with a 7-day soft-delete grace period

## Phase 7: Production readiness
- [ ] Add a Redis-backed cache for repeated questions behind a cache protocol
- [ ] Add a Redis-backed rate limiter implementation
- [ ] Add a background worker (arq or Celery) for ingestion and embeddings
- [ ] Add OpenTelemetry tracing around HTTP requests, retrieval and LLM calls
- [ ] Add Prometheus metrics: request latency, LLM latency, tokens used
- [ ] Add security headers middleware (CSP, HSTS, X-Content-Type-Options)
- [ ] Add a load-test script (Locust) for the search and ask endpoints
- [ ] Add a RAG evaluation harness: a small golden dataset and recall@k / answer-faithfulness metrics
- [ ] Add a Kubernetes manifest set (Deployment, Service, Ingress, HPA) under `deploy/`
- [ ] Add architecture decision records (ADRs) under `docs/adr/` for the key choices
- [ ] Add an architecture diagram and an API overview to the README
