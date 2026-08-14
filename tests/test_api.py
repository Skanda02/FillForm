from __future__ import annotations


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_get_profiles_empty(client):
    response = client.get("/api/profiles")
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 0
    assert data["profiles"] == []


def test_create_and_get_profile(client, sample_profile_data):
    create_resp = client.post("/api/profiles", json=sample_profile_data)
    assert create_resp.status_code == 201
    created = create_resp.get_json()
    assert "id" in created
    assert created["name"] == "Test User"

    get_resp = client.get(f"/api/profiles/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.get_json()["email"] == "test@example.com"


def test_get_profile_not_found(client):
    from bson import ObjectId

    fake_id = str(ObjectId())
    response = client.get(f"/api/profiles/{fake_id}")
    assert response.status_code == 404


def test_update_profile(client, sample_profile_data):
    create_resp = client.post("/api/profiles", json=sample_profile_data)
    profile_id = create_resp.get_json()["id"]

    update_resp = client.put(f"/api/profiles/{profile_id}", json={"name": "Updated Name"})
    assert update_resp.status_code == 200
    assert update_resp.get_json()["name"] == "Updated Name"


def test_delete_profile(client, sample_profile_data):
    create_resp = client.post("/api/profiles", json=sample_profile_data)
    profile_id = create_resp.get_json()["id"]

    delete_resp = client.delete(f"/api/profiles/{profile_id}")
    assert delete_resp.status_code == 200
    assert delete_resp.get_json()["success"] is True

    get_resp = client.get(f"/api/profiles/{profile_id}")
    assert get_resp.status_code == 404


def test_get_default_profile(client, sample_profile_data):
    client.post("/api/profiles", json=sample_profile_data)
    response = client.get("/api/profiles/default")
    assert response.status_code == 200
    assert response.get_json()["name"] == "Test User"


def test_get_default_profile_not_found(client):
    response = client.get("/api/profiles/default")
    assert response.status_code == 404


def test_create_profile_no_data(client):
    response = client.post("/api/profiles", content_type="application/json")
    assert response.status_code == 400


def test_create_profile_with_extended_fields(client, sample_profile_data):
    data = {
        **sample_profile_data,
        "tenth_marks": "95%",
        "puc_marks": "92%",
        "interests": ["web development", "AI/ML"],
    }
    response = client.post("/api/profiles", json=data)
    assert response.status_code == 201
    profile = response.get_json()
    assert profile["college"] == "ABC College"
    assert profile["usn"] == "1AB20CS001"
    assert profile["graduation_year"] == 2026
    assert profile["tenth_marks"] == "95%"
    assert profile["puc_marks"] == "92%"
    assert profile["overall_cgpa"] == 8.5
    assert profile["active_backlogs"] == 0
    assert profile["skills"] == ["Python", "JavaScript"]
    assert profile["interests"] == ["web development", "AI/ML"]


def test_auth_profile_stores_extended_fields(client, sample_profile_data):
    with client.session_transaction() as sess:
        sess["user_id"] = "507f1f77bcf86cd799439011"
    data = {
        **sample_profile_data,
        "tenth_marks": "95%",
        "interests": ["AI/ML"],
    }
    response = client.post("/api/auth/profile", json=data)
    assert response.status_code == 201
    profile = response.get_json()
    assert profile["college"] == "ABC College"
    assert profile["usn"] == "1AB20CS001"
    assert profile["graduation_year"] == 2026
    assert profile["overall_cgpa"] == 8.5
    assert profile["skills"] == ["Python", "JavaScript"]
    assert profile["interests"] == ["AI/ML"]


def test_analyze_no_data(client):
    response = client.post("/api/analyze")
    assert response.status_code == 400


def test_check_eligibility_missing_params(client):
    response = client.post("/api/check-eligibility", json={"submission_id": 1})
    assert response.status_code == 400
    assert "required" in response.get_json()["error"]


def test_calendar_status(client):
    from bson import ObjectId

    fake_id = str(ObjectId())
    response = client.get(f"/api/calendar/status?profile_id={fake_id}")
    assert response.status_code == 200
    assert response.get_json()["connected"] is False


def test_calendar_status_no_profile_id(client):
    response = client.get("/api/calendar/status")
    assert response.status_code == 400


def test_auth_me_not_authenticated(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_auth_logout(client):
    response = client.post("/api/auth/logout")
    assert response.status_code == 200
    assert response.get_json()["success"] is True


def test_autofill_start(client, monkeypatch):
    from backend.routes import api as api_module

    def fake_start_autofill(url, profile_id):
        return {
            "started": True,
            "url": url,
            "filled": ["name", "email"],
            "missing": ["cgpa"],
            "total_fields": 3,
        }

    monkeypatch.setattr(api_module, "start_autofill", fake_start_autofill)

    response = client.post(
        "/api/autofill/start",
        json={"url": "https://example.com/form", "profile_id": "507f1f77bcf86cd799439011"},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["started"] is True
    assert data["url"] == "https://example.com/form"
    assert data["filled"] == ["name", "email"]
    assert data["missing"] == ["cgpa"]
    assert data["total_fields"] == 3


def test_autofill_start_missing_params(client, monkeypatch):
    from backend.routes import api as api_module

    called = False

    def fake_start_autofill(url, profile_id):
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(api_module, "start_autofill", fake_start_autofill)

    response = client.post("/api/autofill/start", json={"url": "https://example.com/form"})
    assert response.status_code == 400
    assert "required" in response.get_json()["error"]
    assert called is False


def test_autofill_start_no_data(client, monkeypatch):
    from backend.routes import api as api_module

    called = False

    def fake_start_autofill(url, profile_id):
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(api_module, "start_autofill", fake_start_autofill)

    response = client.post("/api/autofill/start", content_type="application/json")
    assert response.status_code == 400
    assert called is False


def test_autofill_start_profile_not_found(client, monkeypatch):
    from backend.routes import api as api_module

    def fake_start_autofill(url, profile_id):
        return {"error": "Profile not found", "started": False}

    monkeypatch.setattr(api_module, "start_autofill", fake_start_autofill)

    response = client.post(
        "/api/autofill/start",
        json={"url": "https://example.com/form", "profile_id": "507f1f77bcf86cd799439011"},
    )
    assert response.status_code == 400
    assert response.get_json()["error"] == "Profile not found"


def test_autofill_start_service_error(client, monkeypatch):
    from backend.routes import api as api_module

    def fake_start_autofill(url, profile_id):
        raise RuntimeError("browser crashed")

    monkeypatch.setattr(api_module, "start_autofill", fake_start_autofill)

    response = client.post(
        "/api/autofill/start",
        json={"url": "https://example.com/form", "profile_id": "507f1f77bcf86cd799439011"},
    )
    assert response.status_code == 500


def test_autofill_route_success(client, monkeypatch):
    from backend.routes import api as api_module

    calls = []

    def fake_start_autofill(url, profile_id):
        calls.append((url, profile_id))
        return {"started": True, "url": url, "filled": ["name"], "missing": [], "total_fields": 1}

    monkeypatch.setattr(api_module, "start_autofill", fake_start_autofill)

    response = client.post(
        "/api/autofill",
        json={"url": "https://example.com/form", "profile_id": "507f1f77bcf86cd799439011"},
    )
    assert response.status_code == 200
    assert response.get_json()["started"] is True
    assert calls == [("https://example.com/form", "507f1f77bcf86cd799439011")]


def test_autofill_route_missing_params(client, monkeypatch):
    from backend.routes import api as api_module

    called = False

    def fake_start_autofill(url, profile_id):
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(api_module, "start_autofill", fake_start_autofill)

    response = client.post("/api/autofill", json={"url": "https://example.com/form"})
    assert response.status_code == 400
    assert "required" in response.get_json()["error"]
    assert called is False


def test_autofill_route_no_data(client, monkeypatch):
    from backend.routes import api as api_module

    called = False

    def fake_start_autofill(url, profile_id):
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(api_module, "start_autofill", fake_start_autofill)

    response = client.post("/api/autofill", content_type="application/json")
    assert response.status_code == 400
    assert called is False


def test_autofill_status(client, monkeypatch):
    from backend.routes import api as api_module

    def fake_get_form_state():
        return {"url": "https://example.com/form", "filled": ["name"], "missing": ["cgpa"], "total_fields": 2}

    monkeypatch.setattr(api_module, "get_form_state", fake_get_form_state)

    response = client.get("/api/autofill/status")
    assert response.status_code == 200
    data = response.get_json()
    assert data["url"] == "https://example.com/form"
    assert data["filled"] == ["name"]
    assert data["missing"] == ["cgpa"]
    assert data["total_fields"] == 2


def test_autofill_status_service_error(client, monkeypatch):
    from backend.routes import api as api_module

    def fake_get_form_state():
        raise RuntimeError("browser not running")

    monkeypatch.setattr(api_module, "get_form_state", fake_get_form_state)

    response = client.get("/api/autofill/status")
    assert response.status_code == 500


def test_autofill_close(client, monkeypatch):
    from backend.routes import api as api_module

    def fake_close_browser():
        return {"closed": True}

    monkeypatch.setattr(api_module, "close_browser", fake_close_browser)

    response = client.post("/api/autofill/close")
    assert response.status_code == 200
    assert response.get_json() == {"closed": True}
