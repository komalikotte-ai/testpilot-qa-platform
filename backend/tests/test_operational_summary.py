from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestCase, TestResult, TestRun, TestSuite


def test_operational_summary_combines_inventory_and_recent_execution(client):
    db = SessionLocal()
    suite = TestSuite(name="Operations snapshot")
    db.add(suite)
    db.flush()
    case = TestCase(suite_id=suite.id, name="Home", target_path="/", expected_status=200)
    db.add(case)
    db.flush()
    run = TestRun(
        suite_id=suite.id,
        target_url="https://example.com",
        status="completed",
        total=1,
        passed=1,
        failed=0,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()
    db.add(TestResult(
        run_id=run.id,
        case_id=case.id,
        case_name=case.name,
        status="passed",
        expected_status=200,
        actual_status=200,
        duration_ms=25,
    ))
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/operational-summary?days=7")

    assert response.status_code == 200
    payload = response.json()
    assert payload["inventory"] == {
        "active_suites": 1,
        "active_cases": 1,
        "tested_cases": 1,
        "untested_cases": 0,
        "coverage_percent": 100,
    }
    assert payload["recent_execution"]["runs"] == 1
    assert payload["recent_execution"]["pass_rate_percent"] == 100


def test_operational_summary_excludes_runs_outside_window(client):
    db = SessionLocal()
    suite = TestSuite(name="Old execution")
    db.add(suite)
    db.flush()
    db.add(TestRun(
        suite_id=suite.id,
        target_url="https://example.com",
        status="completed",
        total=1,
        passed=0,
        failed=1,
        started_at=datetime.now(timezone.utc) - timedelta(days=20),
    ))
    db.commit()
    db.close()

    payload = client.get("/api/v1/analytics/operational-summary?days=7").json()

    assert payload["recent_execution"]["runs"] == 0
    assert payload["recent_execution"]["failed_checks"] == 0


def test_operational_summary_validates_window(client):
    assert client.get("/api/v1/analytics/operational-summary?days=0").status_code == 422
    assert client.get("/api/v1/analytics/operational-summary?days=91").status_code == 422
