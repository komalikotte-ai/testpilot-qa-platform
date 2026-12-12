from app.db.session import SessionLocal
from app.models.entities import TestResult, TestRun, TestSuite


def _seed_run(*, status="completed"):
    db = SessionLocal()
    suite = TestSuite(name="Release candidate suite")
    db.add(suite)
    db.flush()
    run = TestRun(
        suite_id=suite.id,
        target_url="https://example.com",
        status=status,
        total=2,
        passed=1,
        failed=1,
    )
    db.add(run)
    db.flush()
    db.add_all([
        TestResult(
            run_id=run.id, case_id=1, case_name="Health endpoint",
            status="passed", actual_status=200, expected_status=200,
            duration_ms=120, error_message="",
        ),
        TestResult(
            run_id=run.id, case_id=2, case_name="Checkout endpoint",
            status="failed", actual_status=503, expected_status=200,
            duration_ms=280, error_message="upstream unavailable",
        ),
    ])
    db.commit()
    ids = (suite.id, run.id)
    db.close()
    return ids


def test_quality_gate_blocks_run_that_misses_release_thresholds(client):
    suite_id, run_id = _seed_run()
    configured = client.put(
        f"/api/v1/suites/{suite_id}/quality-gate",
        json={
            "minimum_pass_rate": 90,
            "maximum_failed_cases": 0,
            "maximum_duration_ms": 1000,
            "enabled": True,
        },
    )
    assert configured.status_code == 200

    response = client.get(f"/api/v1/runs/{run_id}/quality-gate")

    assert response.status_code == 200
    payload = response.json()
    assert payload["decision"] == "fail"
    assert payload["metrics"]["pass_rate"] == 50
    assert payload["metrics"]["duration_ms"] == 400
    assert {item["key"] for item in payload["checks"]} == {
        "minimum_pass_rate", "maximum_failed_cases", "maximum_duration_ms"
    }
    assert all(not item["passed"] for item in payload["checks"] if item["key"] != "maximum_duration_ms")


def test_quality_gate_can_be_updated_and_pass(client):
    suite_id, run_id = _seed_run()
    client.put(
        f"/api/v1/suites/{suite_id}/quality-gate",
        json={"minimum_pass_rate": 40, "maximum_failed_cases": 1},
    )
    updated = client.put(
        f"/api/v1/suites/{suite_id}/quality-gate",
        json={"minimum_pass_rate": 50, "maximum_failed_cases": 1},
    )
    assert updated.status_code == 200
    response = client.get(f"/api/v1/runs/{run_id}/quality-gate")
    assert response.json()["decision"] == "pass"


def test_disabled_quality_gate_reports_metrics_without_blocking(client):
    suite_id, run_id = _seed_run()
    client.put(
        f"/api/v1/suites/{suite_id}/quality-gate",
        json={"minimum_pass_rate": 100, "maximum_failed_cases": 0, "enabled": False},
    )

    response = client.get(f"/api/v1/runs/{run_id}/quality-gate")

    assert response.status_code == 200
    assert response.json()["decision"] == "pass"
    assert response.json()["enforced"] is False


def test_quality_gate_rejects_running_runs_and_invalid_policies(client):
    suite_id, running_run_id = _seed_run(status="running")
    invalid = client.put(
        f"/api/v1/suites/{suite_id}/quality-gate",
        json={"minimum_pass_rate": 101},
    )
    assert invalid.status_code == 422

    client.put(
        f"/api/v1/suites/{suite_id}/quality-gate",
        json={"minimum_pass_rate": 80, "maximum_failed_cases": 0},
    )
    response = client.get(f"/api/v1/runs/{running_run_id}/quality-gate")
    assert response.status_code == 409


def test_quality_gate_returns_not_found_when_unconfigured(client):
    suite_id, run_id = _seed_run()
    assert client.get(f"/api/v1/suites/{suite_id}/quality-gate").status_code == 404
    assert client.get(f"/api/v1/runs/{run_id}/quality-gate").status_code == 404
