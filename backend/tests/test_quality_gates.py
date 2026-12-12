from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestRun, TestSuite


def _add_run(db, suite_id, *, passed, failed, started_at=None):
    run = TestRun(
        suite_id=suite_id,
        target_url="https://example.com",
        status="completed",
        total=passed + failed,
        passed=passed,
        failed=failed,
        started_at=started_at or datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()
    return run


def test_quality_gate_passes_when_recent_run_sample_meets_policy(client):
    db = SessionLocal()
    suite = TestSuite(name="Stable checkout")
    db.add(suite)
    db.flush()
    _add_run(db, suite.id, passed=8, failed=0)
    _add_run(db, suite.id, passed=7, failed=1)
    db.commit()
    db.close()

    response = client.get(
        "/api/v1/quality-gates/suites?min_runs=2&max_failure_rate=6.25&recent_runs=5"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["passed"] is True
    assert payload["suites"][0]["sample_runs"] == 2
    assert payload["suites"][0]["failure_rate_percent"] == 6.25
    assert payload["suites"][0]["reasons"] == []


def test_quality_gate_fails_for_insufficient_run_history(client):
    db = SessionLocal()
    suite = TestSuite(name="New suite")
    db.add(suite)
    db.flush()
    _add_run(db, suite.id, passed=3, failed=0)
    db.commit()
    db.close()

    payload = client.get(
        "/api/v1/quality-gates/suites?min_runs=2&max_failure_rate=0"
    ).json()

    assert payload["summary"]["passed"] is False
    assert payload["suites"][0]["passed"] is False
    assert "insufficient_completed_runs" in payload["suites"][0]["reasons"]


def test_quality_gate_uses_only_the_most_recent_configured_runs(client):
    db = SessionLocal()
    suite = TestSuite(name="Recent sample")
    db.add(suite)
    db.flush()
    now = datetime.now(timezone.utc)
    _add_run(db, suite.id, passed=0, failed=5, started_at=now - timedelta(days=3))
    _add_run(db, suite.id, passed=5, failed=0, started_at=now - timedelta(days=2))
    _add_run(db, suite.id, passed=5, failed=0, started_at=now - timedelta(days=1))
    db.commit()
    db.close()

    payload = client.get(
        "/api/v1/quality-gates/suites?min_runs=2&max_failure_rate=0&recent_runs=2"
    ).json()

    assert payload["summary"]["passed"] is True
    assert payload["suites"][0]["sample_runs"] == 2
    assert payload["suites"][0]["failed_checks"] == 0


def test_quality_gate_excludes_archived_suites(client):
    suite = client.post("/api/v1/suites", json={"name": "Archived suite"}).json()
    assert client.post(f"/api/v1/suites/{suite['id']}/archive").status_code == 200

    payload = client.get("/api/v1/quality-gates/suites").json()

    assert payload["summary"]["total_suites"] == 0
    assert payload["summary"]["passed"] is False


def test_quality_gate_rejects_invalid_policy_bounds(client):
    assert client.get("/api/v1/quality-gates/suites?min_runs=0").status_code == 422
    assert client.get("/api/v1/quality-gates/suites?max_failure_rate=101").status_code == 422
    assert client.get("/api/v1/quality-gates/suites?recent_runs=0").status_code == 422
