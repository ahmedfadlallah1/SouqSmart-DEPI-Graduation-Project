import base64
import io

from fastapi.testclient import TestClient
from PIL import Image
from app.main import app
from app.auth import create_session_token

FIRST = {"sub": "profile-test-1", "email": "demo@example.test", "name": "Google Demo", "picture": None}
SECOND = {"sub": "profile-test-2", "email": "demo@example.test", "name": "", "picture": None}
PATH = "/api/v1/auth/me"


def headers(user):
    return {"Authorization": f"Bearer {create_session_token(user)}"}


def test_profile_defaults_and_persistence_after_new_sign_in(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr("app.routes.auth.verify_google_token", lambda _: FIRST)
    response = client.get(PATH, headers=headers(FIRST))
    assert response.json()["name"] == FIRST["name"]
    assert response.json()["usual_budget_egp"] is None
    assert response.json()["favorite_category"] is None
    assert response.json()["favorite_brands"] == []
    assert client.patch(PATH, headers=headers(FIRST), json={
        "display_name": "  SouqSmart Demo  ", "favorite_category": "phones",
        "usual_budget_egp": 15000, "favorite_brands": ["Sony", "sony", "Samsung"],
    }).json()["name"] == "SouqSmart Demo"

    profile = client.get(PATH, headers=headers(FIRST)).json()
    assert profile["favorite_brands"] == ["sony", "Samsung"]
    assert client.patch(PATH, headers=headers(FIRST), json={"display_name": "Edited separately"}).json()["usual_budget_egp"] == 15000
    profile = client.get(PATH, headers=headers(FIRST)).json()
    assert client.get(PATH).status_code == 401
    signed_in = client.post("/api/v1/auth/google", json={"credential": "mocked-provider"}).json()
    assert signed_in["user"] == profile
    assert client.get(PATH, headers={"Authorization": "Bearer " + signed_in["token"]}).json() == profile

    # Even an account with the same email is a different shopper when its subject differs.
    other = client.get(PATH, headers=headers(SECOND)).json()
    assert other["name"] == "" and other["usual_budget_egp"] is None
    assert client.patch(PATH, headers=headers(SECOND), json={
        "display_name": "Other shopper", "sub": FIRST["sub"]
    }).status_code == 422
    assert client.get(PATH, headers=headers(FIRST)).json() == profile


def test_avatar_upload_reencoding_keep_reset_and_validation():
    user = {**FIRST, "sub": "profile-avatar"}
    client = TestClient(app)
    auth = headers(user)
    assert client.patch(PATH, json={"display_name": "Test"}).status_code == 401
    for invalid in ({"email": "other@example.test"}, {"usual_budget_egp": -1},
                    {"avatar": "data:image/svg+xml;base64,PHN2Zz4="},
                    {"avatar": "data:image/jpeg;base64,PHN2Zz4="}):
        assert client.patch(PATH, headers=auth, json={"display_name": "Test", **invalid}).status_code == 422
    picture = io.BytesIO()
    Image.new("RGB", (400, 300), "#2454d6").save(picture, format="JPEG", comment=b"strip this")
    submitted = "data:image/jpeg;base64," + base64.b64encode(picture.getvalue()).decode()
    result = client.patch(PATH, headers=auth, json={"display_name": "Test", "avatar": submitted})
    assert result.status_code == 200
    stored = result.json()["avatar"]
    assert stored.startswith("data:image/jpeg;base64,") and stored != submitted
    with Image.open(io.BytesIO(base64.b64decode(stored.split(",")[1]))) as decoded:
        assert decoded.size == (256, 192) and not decoded.info.get("comment")
    assert client.patch(PATH, headers=auth, json={"display_name": "New"}).json()["avatar"] == stored
    assert client.patch(PATH, headers=auth, json={"display_name": "New", "avatar": None}).json()["avatar"] is None
