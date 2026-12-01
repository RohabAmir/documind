# CommitPilot history

Automated changes made by CommitPilot.

- 2026-12-01: **Add X-Request-ID middleware** — Every response now carries an X-Request-ID header, reusing a valid incoming ID or generating one, which gives clients and logs a correlation handle. The ID is also stored on request.state for the upcoming error handler. make check passes. (files: ROADMAP.md, backend/app/main.py, backend/app/core/request_id.py, backend/tests/test_request_id.py)
