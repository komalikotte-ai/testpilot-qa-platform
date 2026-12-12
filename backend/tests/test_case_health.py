from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestCase, TestResult, TestRun, TestSuite


def test_case_freshness_reports_never_run_and_stale_cases(client):
    db = SessionLocal()
    try:
        suite = TestSuite(name="Freshness suite", description="Coverage health")
        db.add(suite)
        db.flush()
        never_run = TestCase(
            suite_id=suite.id, name="Never executed", target_path="/never", expected_status=200
        )
        stale = TestCase(
            suite_id=suite.id, name="Old execution", target_path="/old", expected_status=200
        )
        fresh = TestCase(
            suite_id=suite.id, name="Recent execution", target_path="/fresh", expected_status=200
        )
        db.add_all([never_run, stale, fresh])
        db.flush()

        for case, age_days in ((stale, 45), (fresh, 2)):
            run = TestRun(
                suite_id=suite.id,
                target_url="https://example.com",
                status="completed",
                total=1,
                passed=1,
                failed=0,
                started_at=datetime.now(timezone.utc) - timedelta(days=age_days),
            )
            db.add(run)
            db.flush()
            db.add(TestResult(
                run_id=run.id,
                case_id=case.id,
                case_name=case.name,
                status="passed",
                actual_status=200,
                expected_status=200,
                duration_ms=120,
                error_message="",
            ))
        db.commit()

        response = client.get(
            "/api/v1/analytics/case-freshness",
            params={"stale_after_days": 30, "suite_id": suite.id},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["total_cases"] == 2
        assert payload["never_executed"] == 1
        assert payload["stale_cases"] == 2
        assert {item["case_name"] for item in payload["items"]} == {
            "Never executed", "Old execution"
        }
    finally:
        db.close()


def test_case_freshness_can_include_recent_cases(client):
    response = client.get(
        "/api/v1/analytics/case-freshness",
        params={"include_fresh": "true", "limit": 1},
    )
    assert response.status_code == 200
    assert len(response.json()["items"]) <= 1


def test_case_freshness_validates_threshold(client):
    response = client.get("/api/v1/analytics/case-freshness?stale_after_days=0")
    assert response.status_code == 422
