-- Apply once to existing PostgreSQL deployments. New databases receive
-- these indexes automatically from the SQLAlchemy model metadata.
CREATE INDEX IF NOT EXISTS ix_test_runs_suite_started
    ON test_runs (suite_id, started_at DESC);

CREATE INDEX IF NOT EXISTS ix_test_runs_status_started
    ON test_runs (status, started_at DESC);

CREATE INDEX IF NOT EXISTS ix_test_results_case_run
    ON test_results (case_id, run_id);

CREATE INDEX IF NOT EXISTS ix_test_results_run_status
    ON test_results (run_id, status);
