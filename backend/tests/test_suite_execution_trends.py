from datetime import datetime, timezone
from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun


def test_suite_execution_trends_return_zero_filled_daily_points(client):
    db = SessionLocal()
    suite = TestSuite(name="Daily suite trend")
    db.add(suite)
    db.flush()
    run = TestRun(
        suite_id=suite.id, target_url="https://example.com",
        status="completed", total=3, passed=2, failed=1,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/suite-execution-trends?days=7")
    assert response.status_code == 200
    row = next(item for item in response.json() if item["suite_name"] == "Daily suite trend")
    assert len(row["points"]) == 7
    assert sum(point["runs"] for point in row["points"]) == 1
    assert sum(point["passed_checks"] for point in row["points"]) == 2
    assert sum(point["failed_checks"] for point in row["points"]) == 1


def test_suite_execution_trends_validate_window(client):
    assert client.get("/api/v1/analytics/suite-execution-trends?days=120").status_code == 422
