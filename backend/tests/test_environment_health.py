from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestResult, TestRun, TestSuite


def _record(db, suite_id, host, status, duration, days_ago=0):
    run = TestRun(
        suite_id=suite_id,
        target_url=f"https://{host}/",
        status="completed",
        total=1,
        passed=int(status == "passed"),
        failed=int(status == "failed"),
        started_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
    )
    db.add(run)
    db.flush()
    db.add(TestResult(
        run_id=run.id,
        case_id=1,
        case_name="Health probe",
        status=status,
        expected_status=200,
        actual_status=200 if status == "passed" else 500,
        duration_ms=duration,
    ))


def test_environment_health_scores_success_and_latency(client):
    db = SessionLocal()
    suite = TestSuite(name="Environment checks")
    db.add(suite)
    db.flush()
    _record(db, suite.id, "stable.example.com", "passed", 100)
    _record(db, suite.id, "stable.example.com", "passed", 150)
    _record(db, suite.id, "unstable.example.com", "failed", 9000)
    _record(db, suite.id, "unstable.example.com", "passed", 7000)
    db.commit()
    db.close()

    payload = client.get("/api/v1/analytics/environment-health?latency_budget_ms=3000").json()

    assert payload["summary"]["environments"] == 2
    assert payload["environments"][0]["host"] == "stable.example.com"
    assert payload["environments"][0]["health_band"] == "healthy"
    assert payload["environments"][1]["health_band"] == "critical"


def test_environment_health_limits_recent_runs_per_host(client):
    db = SessionLocal()
    suite = TestSuite(name="Recent host sample")
    db.add(suite)
    db.flush()
    _record(db, suite.id, "recent.example.com", "failed", 1000, days_ago=3)
    _record(db, suite.id, "recent.example.com", "passed", 1000, days_ago=2)
    _record(db, suite.id, "recent.example.com", "passed", 1000, days_ago=1)
    db.commit()
    db.close()

    item = client.get("/api/v1/analytics/environment-health?runs_per_host=2").json()["environments"][0]

    assert item["runs_observed"] == 2
    assert item["passed_checks"] == 2
    assert item["failed_checks"] == 0


def test_environment_health_validates_policy_bounds(client):
    assert client.get("/api/v1/analytics/environment-health?runs_per_host=0").status_code == 422
    assert client.get("/api/v1/analytics/environment-health?latency_budget_ms=0").status_code == 422
