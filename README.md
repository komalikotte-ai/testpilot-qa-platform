# TestPilot QA Platform

A collaborative MVP for managing QA test suites, defining test cases, running browser smoke checks with Playwright, and reviewing execution results.

## Stack
- Frontend: React, TypeScript, Vite
- Backend: Python, FastAPI, SQLAlchemy, Pydantic
- Database: PostgreSQL (Docker Compose) or SQLite for quick local development
- Browser automation: Playwright
- Backend tests: Pytest

## MVP capabilities
- Create, view, update, and delete test suites
- Create, view, update, and delete test cases
- Associate test cases with suites
- Execute a suite against a target URL using Playwright
- Record pass/fail results, response status, duration, and error details
- View recent runs and run details
- Health endpoint and interactive API docs

> Safety note: TestPilot only navigates to the target URL explicitly supplied by the user. Use it only against systems you own or are authorized to test. The MVP does not crawl arbitrary sites or execute user-provided code.

## Quick start (Windows PowerShell)

### 1. Start PostgreSQL (recommended)
From the project root:
```powershell
docker compose up -d db
```
If Docker is unavailable, use SQLite:
```powershell
Copy-Item backend/.env.example backend/.env
# Keep DATABASE_URL=sqlite:///./testpilot.db in backend/.env
```

For PostgreSQL, copy the example and set:
```env
DATABASE_URL=postgresql+psycopg://testpilot:testpilot_dev_password@localhost:5432/testpilot
```

### 2. Start the backend
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install chromium
uvicorn app.main:app --reload
```
API: http://127.0.0.1:8000
Docs: http://127.0.0.1:8000/docs

### 3. Start the frontend (new terminal)
```powershell
cd frontend
npm install
npm run dev
```
Frontend: http://localhost:5173

### 4. Run backend tests
From `backend` with its virtual environment active:
```powershell
pytest -q
```
The API tests use an isolated SQLite test database and do not require PostgreSQL.

### 5. Run frontend checks
From `frontend`:
```powershell
npm install
npm run build
```

## Environment variables
See `backend/.env.example`. The frontend uses `VITE_API_URL` and defaults to `http://127.0.0.1:8000`.

Browser execution blocks target URLs that resolve to loopback, private, link-local, or other non-public IP addresses. For a trusted local development environment that intentionally tests a local service, set `ALLOW_PRIVATE_TARGETS=true` in the backend environment. Do not enable this when the API is exposed to untrusted users. The execution service rechecks browser requests so redirects and subresources are subject to the same policy.

## Project structure
```text
backend/
  app/
    api/routes/       API endpoints
    core/             configuration
    db/               database setup
    models/            SQLAlchemy models
    schemas/           Pydantic schemas
    services/          Playwright execution service
  tests/               pytest API tests
frontend/
  src/                 React UI and API client
docs/                  architecture and collaboration guide
```

## Collaboration workflow
- `main`: stable baseline
- `develop`: integration branch
- `feature/<name>`: individual work
- All PRs target `develop`; require review and passing CI.
- Avoid overlapping ownership of the same files. Agree on API/schema changes before implementation.

See `CONTRIBUTING.md` and `docs/TEAM_PLAN.md`.

## Current limitations / next steps
This is an MVP, not a production-hardened hosted SaaS. AI-assisted failure analysis is a planned extension and is not implemented in this baseline. It also has no user accounts, multi-tenant isolation, background job queue, secret vault, or hosted browser workers. Add authentication and role-based permissions before exposing it to untrusted users or the public internet.
