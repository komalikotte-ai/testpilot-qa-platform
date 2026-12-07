# Contributing

## Branching
- `main` is the stable branch.
- `develop` is the integration branch.
- Create `feature/<short-description>`, `fix/<short-description>`, or `test/<short-description>` from the latest `develop`.
- Open PRs against `develop`, not `main`.

## Rules
1. Do not commit directly to `main` or `develop`.
2. Keep PRs focused and reviewable.
3. Add or update tests for behavior changes.
4. Run backend tests and frontend build before opening a PR.
5. Never commit `.env`, credentials, database dumps, or personal data.
6. Explain what changed, how it was tested, and any known limitations.
7. Coordinate API/schema changes before parallel implementation.

## Commit convention
- `feat: add suite filtering`
- `fix: handle missing test case`
- `test: cover suite deletion`
- `docs: explain local setup`
- `refactor: isolate execution service`
- `chore: configure CI`

## Local checks
Backend:
```bash
cd backend
pytest -q
```
Frontend:
```bash
cd frontend
npm ci
npm run build
```
