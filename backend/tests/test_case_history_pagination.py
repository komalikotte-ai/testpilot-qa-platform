from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestCase, TestRun, TestResult


def test_case_history_page_filters_and_paginates(client):
    db = SessionLocal()
    suite = TestSuite(name="Case history pagination")
    db.add(suite)
    db.flush()
    case = TestCase(suite_id=suite.id, name="Login", target_path="/login")
    db.add(case)
    db.flush()
    for index, status in enumerate(("passed", "failed", "failed")):
        run = TestRun(
            suite_id=suite.id, target_url="https://example.com",
            status="completed_with_failures" if status == "failed" else "completed",
            total=1, passed=1 if status == "passed" else 0, failed=1 if status == "failed" else 0,
        )
        db.add(run)
        db.flush()
        db.add(TestResult(
            run_id=run.id, case_id=case.id, case_name=case.name,
            status=status, expected_status=200, actual_status=500 if status == "failed" else 200,
            duration_ms=100 + index,
        ))
    case_id = case.id
    db.commit()
    db.close()

    page = client.get(f"/api/v1/cases/{case_id}/history/page?limit=1&offset=0")
    failures = client.get(f"/api/v1/cases/{case_id}/history/page?status=failed")

    assert page.status_code == 200
    assert page.json()["total"] == 3
    assert len(page.json()["items"]) == 1
    assert failures.json()["total"] == 2
    assert all(item["status"] == "failed" for item in failures.json()["items"])


def test_case_history_page_validates_case_and_bounds(client):
    assert client.get("/api/v1/cases/999999/history/page").status_code == 404
    assert client.get("/api/v1/cases/1/history/page?limit=101").status_code == 422
    assert client.get("/api/v1/cases/1/history/page?status=skipped").status_code == 422
