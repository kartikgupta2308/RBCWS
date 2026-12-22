from app import create_app


def make_client():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DEMO_USERNAME": "tester",
            "DEMO_PASSWORD": "safe-test-password",
        }
    )
    return app.test_client()


def test_login_task_lifecycle_and_logout():
    client = make_client()
    assert client.get("/").status_code == 302
    response = client.post(
        "/login", data={"username": "tester", "password": "safe-test-password"}
    )
    assert response.status_code == 302
    assert b"Your task board" in client.get("/").data

    response = client.post("/tasks", data={"title": "Check the dashboard"})
    assert response.status_code == 302
    assert b"Check the dashboard" in client.get("/").data

    with client.session_transaction() as browser_session:
        task_id = browser_session["tasks"][0]["id"]
    response = client.post(f"/tasks/{task_id}/delete")
    assert response.status_code == 302
    assert b"No tasks yet" in client.get("/").data
    assert client.post("/logout").status_code == 302
    assert client.get("/").status_code == 302


def test_invalid_login_and_empty_task_are_rejected():
    client = make_client()
    response = client.post("/login", data={"username": "tester", "password": "wrong"})
    assert response.status_code == 401
    client.post("/login", data={"username": "tester", "password": "safe-test-password"})
    response = client.post("/tasks", data={"title": "  "})
    assert response.status_code == 400
    assert b"Enter a task title." in response.data


def test_get_all_products_returns_mock_json():
    response = make_client().get("/v1/getAllProducts")

    assert response.status_code == 200
    assert response.get_json() == {
        "status": "200 ok",
        "products": [
            {"id": 1, "name": "Practice product 1"},
            {"id": 2, "name": "Practice product 2"},
        ],
    }
