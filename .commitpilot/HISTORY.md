# CommitPilot history

Automated changes made by CommitPilot.

- 2026-12-01: **Add X-Request-ID middleware** — Every response now carries an X-Request-ID header, reusing a valid incoming ID or generating one, which gives clients and logs a correlation handle. The ID is also stored on request.state for the upcoming error handler. make check passes. (files: ROADMAP.md, backend/app/main.py, backend/app/core/request_id.py, backend/tests/test_request_id.py)
- 2026-12-02: **Add structured JSON logging configured by DOCUMIND_LOG_LEVEL** — The first unchecked roadmap item: root logging now writes one JSON object per line to stderr, with the level taken from a validated, case-insensitive `log_level` setting. Extra fields become top-level keys and tracebacks are included. Stdlib only, so no new dependency; 10 new tests, and make check passes (29 backend, 6 frontend). (files: .env.example, ROADMAP.md, backend/app/core/config.py, backend/app/main.py, backend/app/core/logging_config.py, backend/tests/test_logging.py)
