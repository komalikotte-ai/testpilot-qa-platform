# Continuous integration

The GitHub Actions workflow runs backend and frontend validation for pushes
and pull requests targeting `main` or `develop`.

## Backend checks

- Install the pinned runtime dependencies and pytest coverage tooling.
- Compile backend application and test modules to catch syntax errors.
- Run the complete API test suite with line coverage output.
- Upload `coverage.xml` as a short-lived workflow artifact, including when
  tests fail, so reviewers can inspect coverage changes.

The workflow reports coverage but does not enforce a global threshold yet.
A threshold should be introduced only after a trustworthy baseline exists;
setting an arbitrary threshold now could block unrelated maintenance work.

## Frontend checks

The frontend job installs dependencies and runs `npm run build`, which
performs TypeScript type checking before creating the Vite production bundle.

The workflow uses read-only repository permissions, dependency caching, job
timeouts, and concurrency cancellation for superseded runs.
