from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun


def test_run_notes_create_list_and_delete(client):
    db = SessionLocal()
    suite = TestSuite(name="Annotated run")
    db.add(suite)
    db.flush()
    run = TestRun(suite_id=suite.id, target_url="https://example.com",
                  status="completed", total=0, passed=0, failed=0)
    db.add(run)
    db.commit()
    run_id = run.id
    db.close()

    created = client.post(f"/api/v1/runs/{run_id}/notes", json={
        "body": " Investigate intermittent latency ",
        "author": "qa-team",
    })
    assert created.status_code == 201
    note = created.json()
    assert note["body"] == "Investigate intermittent latency"
    assert note["author"] == "qa-team"

    listed = client.get(f"/api/v1/runs/{run_id}/notes")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [note["id"]]

    deleted = client.delete(f"/api/v1/runs/{run_id}/notes/{note['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/runs/{run_id}/notes").json() == []


def test_run_notes_validate_payload_and_scope(client):
    db = SessionLocal()
    suite = TestSuite(name="Note validation")
    db.add(suite)
    db.flush()
    run = TestRun(suite_id=suite.id, target_url="https://example.com",
                  status="completed", total=0, passed=0, failed=0)
    db.add(run)
    db.commit()
    run_id = run.id
    db.close()

    assert client.post(f"/api/v1/runs/{run_id}/notes", json={"body": ""}).status_code == 422
    assert client.post("/api/v1/runs/999/notes", json={"body": "note"}).status_code == 404
    assert client.delete(f"/api/v1/runs/{run_id}/notes/999").status_code == 404
