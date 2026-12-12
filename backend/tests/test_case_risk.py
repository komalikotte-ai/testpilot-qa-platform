from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestCase, TestResult, TestRun, TestSuite


def _case(db, suite_id, name, priority="normal"):
    item = TestCase(
        suite_id=suite_id,
        name=name,
        description="Risk scoring fixture",
        target_path="/",
        expected_status=200,
    )
    item.priority = priority
    db.add(item)
    db.flush()
    return item


def _result(db, suite_id, case, status, started_at):
    run = TestRun(
        suite_id=suite_id,
        target_url="https://example.com",
        status="completed",
        total=1,
        passed=int(status == "passed"),
        failed=int(status == "failed"),
        started_at=started_at,
    )
    db.add(run)
    db.flush()
    db.add(TestResult(
        run_id=run.id,
        case_id=case.id,
        case_name=case.name,
        status=status,
        expected_status=200,
        actual_status=500 if status == "failed" else 200,
        duration_ms=100,
        error_message="HTTP 500" if status == "failed" else "",
    ))


def test_case_risk_ranks_failures_and_critical_priority(client):
    db = SessionLocal()
    suite = TestSuite(name="Checkout")
    db.add(suite)
    db.flush()
    critical = _case(db, suite.id, "Payment authorization", "critical")
    stable = _case(db, suite.id, "Footer links", "low")
    now = datetime.now(timezone.utc)
    for offset in range(3):
        _result(db, suite.id, critical, "failed" if offset < 2 else "passed", now - timedelta(days=offset))
        _result(db, suite.id, stable, "passed", now - timedelta(days=offset))
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/case-risk?samples=5")

    assert response.status_code == 200
    payload = response.json()
    assert payload["items"][0]["case_name"] == "Payment authorization"
    assert payload["items"][0]["risk_band"] == "high"
    assert payload["items"][0]["failure_rate_percent"] == 66.67
    assert payload["summary"]["total_cases"] == 2


def test_case_risk_flags_never_executed_cases(client):
    db = SessionLocal()
    suite = TestSuite(name="Untested")
    db.add(suite)
    db.flush()
    case = _case(db, suite.id, "Unverified path", "high")
    db.commit()
    case_id = case.id
    db.close()

    item = client.get("/api/v1/analytics/case-risk").json()["items"][0]

    assert item["case_id"] == case_id
    assert item["never_executed"] is True
    assert item["risk_score"] == 43
    assert item["risk_band"] == "medium"


def test_case_risk_uses_only_the_latest_configured_samples(client):
    db = SessionLocal()
    suite = TestSuite(name="Recent failures")
    db.add(suite)
    db.flush()
    case = _case(db, suite.id, "Recently stable")
    now = datetime.now(timezone.utc)
    _result(db, suite.id, case, "failed", now - timedelta(days=4))
    _result(db, suite.id, case, "passed", now - timedelta(days=2))
    _result(db, suite.id, case, "passed", now - timedelta(days=1))
    db.commit()
    db.close()

    item = client.get("/api/v1/analytics/case-risk?samples=2").json()["items"][0]

    assert item["sample_runs"] == 2
    assert item["failed_runs"] == 0
    assert item["failure_rate_percent"] == 0


def test_case_risk_validates_bounds(client):
    assert client.get("/api/v1/analytics/case-risk?samples=0").status_code == 422
    assert client.get("/api/v1/analytics/case-risk?stale_after_days=0").status_code == 422
    assert client.get("/api/v1/analytics/case-risk?limit=0").status_code == 422
