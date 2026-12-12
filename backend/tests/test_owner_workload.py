from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestCase, TestCaseOwner, TestResult, TestRun, TestSuite


def test_owner_workload_counts_assignments_and_recent_failures(client):
    db = SessionLocal()
    suite = TestSuite(name="Owner workload")
    db.add(suite)
    db.flush()
    case = TestCase(suite_id=suite.id, name="Checkout", target_path="/checkout", expected_status=200)
    db.add(case)
    db.flush()
    db.add(TestCaseOwner(case_id=case.id, owner="qa-owner"))
    run = TestRun(suite_id=suite.id, target_url="https://example.com", status="completed", total=1, passed=0, failed=1, started_at=datetime.now(timezone.utc))
    db.add(run)
    db.flush()
    db.add(TestResult(run_id=run.id, case_id=case.id, case_name=case.name, status="failed", expected_status=200, actual_status=500, duration_ms=20, error_message="HTTP 500"))
    db.commit()
    db.close()

    payload = client.get("/api/v1/analytics/owner-workload").json()

    assert payload["summary"]["owners"] == 1
    assert payload["owners"][0]["owner"] == "qa-owner"
    assert payload["owners"][0]["assigned_cases"] == 1
    assert payload["owners"][0]["cases_with_recent_failures"] == 1
    assert payload["owners"][0]["recent_failed_results"] == 1


def test_owner_workload_excludes_old_failures_from_recent_window(client):
    db = SessionLocal()
    suite = TestSuite(name="Old owner failure")
    db.add(suite)
    db.flush()
    case = TestCase(suite_id=suite.id, name="Profile", target_path="/profile", expected_status=200)
    db.add(case)
    db.flush()
    db.add(TestCaseOwner(case_id=case.id, owner="qa-owner"))
    run = TestRun(suite_id=suite.id, target_url="https://example.com", status="completed", total=1, passed=0, failed=1, started_at=datetime.now(timezone.utc) - timedelta(days=60))
    db.add(run)
    db.flush()
    db.add(TestResult(run_id=run.id, case_id=case.id, case_name=case.name, status="failed", expected_status=200, actual_status=500, duration_ms=20))
    db.commit()
    db.close()

    item = client.get("/api/v1/analytics/owner-workload?days=30").json()["owners"][0]

    assert item["cases_with_recent_failures"] == 0
    assert item["recent_failed_results"] == 0


def test_owner_workload_validates_window(client):
    assert client.get("/api/v1/analytics/owner-workload?days=0").status_code == 422
