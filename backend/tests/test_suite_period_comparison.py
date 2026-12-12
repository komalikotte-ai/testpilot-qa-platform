from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestRun, TestSuite


def _run(db, suite_id, passed, failed, started_at):
    db.add(TestRun(
        suite_id=suite_id,
        target_url="https://example.com",
        status="completed",
        total=passed + failed,
        passed=passed,
        failed=failed,
        started_at=started_at,
    ))


def test_suite_period_comparison_detects_improvement(client):
    db = SessionLocal()
    suite = TestSuite(name="Checkout")
    db.add(suite)
    db.flush()
    now = datetime.now(timezone.utc)
    _run(db, suite.id, 2, 8, now - timedelta(days=20))
    _run(db, suite.id, 9, 1, now - timedelta(days=2))
    db.commit()
    db.close()

    payload = client.get("/api/v1/analytics/suite-period-comparison?period_days=14").json()

    item = payload["items"][0]
    assert item["previous_period"]["pass_rate_percent"] == 20
    assert item["current_period"]["pass_rate_percent"] == 90
    assert item["pass_rate_change_points"] == 70
    assert item["trend"] == "improving"


def test_suite_period_comparison_handles_missing_baseline(client):
    db = SessionLocal()
    suite = TestSuite(name="New suite")
    db.add(suite)
    db.flush()
    _run(db, suite.id, 4, 0, datetime.now(timezone.utc) - timedelta(days=1))
    db.commit()
    db.close()

    item = client.get("/api/v1/analytics/suite-period-comparison").json()["items"][0]

    assert item["trend"] == "new_baseline"
    assert item["pass_rate_change_points"] is None


def test_suite_period_comparison_validates_period(client):
    assert client.get("/api/v1/analytics/suite-period-comparison?period_days=0").status_code == 422
    assert client.get("/api/v1/analytics/suite-period-comparison?period_days=91").status_code == 422
