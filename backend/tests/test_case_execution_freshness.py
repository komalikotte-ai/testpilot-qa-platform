from datetime import datetime, timedelta, timezone
from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestCase, TestRun, TestResult


def test_case_execution_freshness_finds_never_run_and_stale_cases(client):
    db = SessionLocal()
    suite = TestSuite(name="Freshness suite")
    db.add(suite)
    db.flush()
    never = TestCase(suite_id=suite.id, name="Never run", target_path="/never")
    stale = TestCase(suite_id=suite.id, name="Old run", target_path="/old")
    fresh = TestCase(suite_id=suite.id, name="Recently run", target_path="/fresh")
    db.add_all([never, stale, fresh])
    db.flush()
    for case, age in ((stale, 45), (fresh, 2)):
        run = TestRun(
            suite_id=suite.id, target_url="https://example.com",
            status="completed", total=1, passed=1, failed=0,
            started_at=datetime.now(timezone.utc) - timedelta(days=age),
        )
        db.add(run)
        db.flush()
        db.add(TestResult(
            run_id=run.id, case_id=case.id, case_name=case.name,
            status="passed", expected_status=200, actual_status=200, duration_ms=10,
        ))
    suite_id = suite.id
    db.commit()
    db.close()

    response = client.get(
        f"/api/v1/analytics/case-execution-freshness?suite_id={suite_id}&stale_after_days=30"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_stale_cases"] == 2
    items = {item["case_name"]: item for item in data["items"]}
    assert items["Never run"]["never_executed"] is True
    assert items["Old run"]["days_since_last_execution"] >= 44
    assert "Recently run" not in items


def test_case_execution_freshness_validates_window(client):
    assert client.get("/api/v1/analytics/case-execution-freshness?stale_after_days=500").status_code == 422
