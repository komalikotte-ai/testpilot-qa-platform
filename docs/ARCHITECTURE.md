# Architecture

## Request flow
React/Vite UI -> FastAPI REST API -> SQLAlchemy -> PostgreSQL.

The execution endpoint loads a suite's test cases, starts a headless Chromium browser through Playwright, navigates to each `target_url + target_path`, compares the resulting HTTP response status with `expected_status`, and persists a run plus per-case results.

## Core entities
- `TestSuite`: named collection of checks.
- `TestCase`: path and expected HTTP status belonging to a suite.
- `TestRun`: one execution of a suite against a base URL.
- `TestResult`: outcome of one case in one run.

## API
- `GET /health`
- `GET/POST /api/v1/suites`
- `GET/PATCH/DELETE /api/v1/suites/{suite_id}`
- `GET/POST /api/v1/cases`
- `PATCH/DELETE /api/v1/cases/{case_id}`
- `POST /api/v1/suites/{suite_id}/runs`
- `GET /api/v1/runs`
- `GET /api/v1/runs/{run_id}`

## Design boundaries
The initial executor performs HTTP navigation/status checks only. It does not yet support arbitrary scripts, DOM assertions, scheduled runs, retries, distributed workers, or parallel execution. These are appropriate future team features.
