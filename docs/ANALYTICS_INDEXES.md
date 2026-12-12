# Analytics query indexes

The analytics API frequently selects recent runs for a suite, scans runs by
status and date, and joins results by case or run. The ORM metadata now declares
composite indexes for those access patterns:

- `test_runs(suite_id, started_at)`
- `test_runs(status, started_at)`
- `test_results(case_id, run_id)`
- `test_results(run_id, status)`

New databases create these indexes through SQLAlchemy metadata. Existing
PostgreSQL databases should apply
`backend/migrations/20261212_add_analytics_indexes.sql` once. The migration
uses `IF NOT EXISTS`, so it can be safely re-applied.

The indexes trade a modest amount of write/storage overhead for faster recent
history, per-suite, per-case, and run-result lookups. Confirm query plans against
production-sized data before adding further indexes; indexes are not free.
