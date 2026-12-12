from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestRun, TestSuite, TestResult


def _add_duration_run(db, suite_id, duration_ms, *, started_at=None, status="completed"):
    run = TestRun(
        suite_id=suite_id,
        target_url="https://example.com",
        status=status,
        total=1,
        passed=1 if status == "completed" else 0,
        failed=0,
        started_at=started_at or datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()
    db.add(TestResult(
        run_id=run.id,
        case_id=1,
        case_name="Homepage",
        status="passed",
        expected_status=200,
        actual_status=200,
        duration_ms=duration_ms,
    ))
    return run


def test_duration_budget_reports_percentiles_and_overruns(client):
    db = SessionLocal()
    suite = TestSuite(name="Duration budget")
    db.add(suite)
    db.flush()
    for duration in (1000, 2000, 3000, 4000, 10000):
        _add_duration_run(db, suite.id, duration)
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/duration-budgets?budget_ms=3500&runs_per_suite=10")

    assert response.status_code == 200
    item = response.json()["suites"][0]
    assert item["sample_runs"] == 5
    assert item["p50_duration_ms"] == 3000
    assert item["p95_duration_ms"] == 10000
    assert item["budget_overruns"] == 2
    assert item["budget_overrun_rate_percent"] == 40
    assert item["within_budget"] is False


def test_duration_budget_uses_only_latest_configured_runs(client):
    db = SessionLocal()
    suite = TestSuite(name="Recent duration budget")
    db.add(suite)
    db.flush()
    now = datetime.now(timezone.utc)
    _add_duration_run(db, suite.id, 90000, started_at=now - timedelta(days=3))
    _add_duration_run(db, suite.id, 1000, started_at=now - timedelta(days=2))
    _add_duration_run(db, suite.id, 1500, started_at=now - timedelta(days=1))
    db.commit()
    db.close()

    item = client.get(
        "/api/v1/analytics/duration-budgets?budget_ms=2000&runs_per_suite=2"
    ).json()["suites"][0]

    assert item["sample_runs"] == 2
    assert item["maximum_duration_ms"] == 1500
    assert item["within_budget"] is True


def test_duration_budget_does_not_count_running_runs(client):
    db = SessionLocal()
    suite = TestSuite(name="Active run exclusion")
    db.add(suite)
    db.flush()
    _add_duration_run(db, suite.id, 90000, status="running")
    db.commit()
    db.close()

    item = client.get("/api/v1/analytics/duration-budgets").json()["suites"][0]

    assert item["sample_runs"] == 0
    assert item["within_budget"] is False
    assert item["p95_duration_ms"] is None


def test_duration_budget_validates_query_bounds(client):
    assert client.get("/api/v1/analytics/duration-budgets?budget_ms=0").status_code == 422
    assert client.get("/api/v1/analytics/duration-budgets?runs_per_suite=0").status_code == 422
