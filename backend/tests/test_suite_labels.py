def test_suite_labels_are_normalized_and_returned(client):
    response = client.post("/api/v1/suites", json={
        "name": "Checkout",
        "description": "Checkout regression coverage",
        "labels": [" Smoke ", "REGRESSION", "smoke"],
    })
    assert response.status_code == 201
    suite = response.json()
    assert suite["labels"] == ["regression", "smoke"]

    listed = client.get("/api/v1/suites?label=SMOKE")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [suite["id"]]


def test_suite_labels_can_be_replaced_and_copied(client):
    created = client.post("/api/v1/suites", json={
        "name": "Payments",
        "labels": ["critical", "api"],
    }).json()

    updated = client.patch(f"/api/v1/suites/{created['id']}", json={
        "labels": [" nightly ", "API"],
    })
    assert updated.status_code == 200
    assert updated.json()["labels"] == ["api", "nightly"]

    duplicate = client.post(f"/api/v1/suites/{created['id']}/duplicate")
    assert duplicate.status_code == 201
    assert duplicate.json()["labels"] == ["api", "nightly"]


def test_suite_labels_enforce_count_and_length_limits(client):
    too_many = client.post("/api/v1/suites", json={
        "name": "Invalid",
        "labels": [f"label-{index}" for index in range(11)],
    })
    assert too_many.status_code == 422

    too_long = client.post("/api/v1/suites", json={
        "name": "Invalid",
        "labels": ["x" * 41],
    })
    assert too_long.status_code == 422
