from datetime import datetime, timedelta, timezone
from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun


def test_trend_comparison_compares_adjacent_equal_periods(client):
    db = SessionLocal()
    suite = TestSuite(name="Period comparison suite")
    db.add(suite)
    db.flush()
    now = datetime.now(timezone.utc)
    recent = TestRun(
        suite_id=suite.id, target_url="https://example.com",
        status="completed", total=2, passed=2, failed=0,
        started_at=now - timedelta(days=1),
    )
    previous = TestRun(
        suite_id=suite.id, target_url="https://example.com",
        status="completed_with_failures", total=2, passed=1, failed=1,
        started_at=now - timedelta(days=8),
    )
    db.add_all([recent, previous])
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/trend-comparison?current_days=7")
    assert response.status_code == 200
    data = response.json()
    assert data["current_period"]["run_count"] >= 1
    assert data["previous_period"]["run_count"] >= 1
    assert data["changes"]["pass_rate_percentage_points"] == 50


def test_trend_comparison_rejects_unsupported_period(client):
    assert client.get("/api/v1/analytics/trend-comparison?current_days=180").status_code == 422
