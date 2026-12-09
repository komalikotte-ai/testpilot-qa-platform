def test_suite_archive_restore_and_list_filtering(client):
    created = client.post("/api/v1/suites", json={"name": "Archived Suite"}).json()
    suite_id = created["id"]

    archived = client.post(f"/api/v1/suites/{suite_id}/archive?reason=Retired%20flow")
    assert archived.status_code == 200
    assert archived.json()["archived"] is True
    assert archived.json()["archived_at"] is not None

    active_ids = [item["id"] for item in client.get("/api/v1/suites").json()]
    archived_ids = [item["id"] for item in client.get("/api/v1/suites?archived=true").json()]
    assert suite_id not in active_ids
    assert suite_id in archived_ids

    restored = client.post(f"/api/v1/suites/{suite_id}/restore")
    assert restored.status_code == 200
    assert restored.json()["archived"] is False
    assert restored.json()["archived_at"] is None


def test_archiving_suite_is_idempotent_and_unknown_suite_is_404(client):
    created = client.post("/api/v1/suites", json={"name": "Archive Me"}).json()
    suite_id = created["id"]

    first = client.post(f"/api/v1/suites/{suite_id}/archive")
    second = client.post(f"/api/v1/suites/{suite_id}/archive")
    assert first.status_code == second.status_code == 200
    assert first.json()["archived_at"] == second.json()["archived_at"]

    assert client.post("/api/v1/suites/9999/archive").status_code == 404
    assert client.post("/api/v1/suites/9999/restore").status_code == 404
