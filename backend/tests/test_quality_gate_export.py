import csv
from io import StringIO

from app.db.session import SessionLocal
from app.models.entities import TestRun, TestSuite


def test_quality_gate_csv_export_includes_policy_results(client):
    db = SessionLocal()
    suite = TestSuite(name="CSV checkout")
    db.add(suite)
    db.flush()
    db.add(TestRun(
        suite_id=suite.id,
        target_url="https://example.com",
        status="completed",
        total=2,
        passed=2,
        failed=0,
    ))
    db.commit()
    db.close()

    response = client.get(
        "/api/v1/quality-gates/suites/export.csv?min_runs=1&max_failure_rate=0"
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(StringIO(response.text)))
    assert rows[0]["suite_name"] == "CSV checkout"
    assert rows[0]["passed"] == "True"
    assert rows[0]["failure_rate_percent"] == "0.0"


def test_quality_gate_csv_export_validates_policy(client):
    assert client.get("/api/v1/quality-gates/suites/export.csv?min_runs=0").status_code == 422
