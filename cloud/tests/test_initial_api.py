from fastapi.testclient import TestClient

from app.config import Settings
from app.config import ConfigurationError
from app.main import create_app


def settings(tmp_path):
    media_path = tmp_path / "media"
    media_path.mkdir()
    return Settings(
        root=tmp_path,
        port=8000,
        database_path=tmp_path / "data" / "visitx.sqlite3",
        media_path=media_path,
        visitx_secret="development-secret-with-at-least-thirty-two-characters",
        public_url="http://127.0.0.1:8000",
        peg_origins=("https://visitx.dev.workpeg.com",),
        workpeg_issuer="https://workpeg.com",
        workpeg_client_id="visitx",
        workpeg_client_secret="",
        workpeg_redirect_uri="",
        debug=True,
        dev_sign_in=True,
    )


def test_health_static_media_and_development_sign_in(tmp_path):
    configured = settings(tmp_path)
    (configured.media_path / "demo.txt").write_text("demo media", encoding="utf-8")
    with TestClient(create_app(configured)) as client:
        assert client.get("/api/v1/health").json() == {"ok": True}
        assert client.get("/media/demo.txt").text == "demo media"
        response = client.post(
            "/api/v1/auth/dev-sign-in",
            json={
                "businessId": "00000000-0000-4000-8000-000000000001",
                "businessName": "Kigali Heritage Museum",
                "subject": "demo-guide",
                "name": "Demo Guide",
                "role": "owner",
            },
        )
        assert response.status_code == 200
        token = response.json()["token"]
        assert client.get("/api/v1/studio/whoami", headers={"Authorization": f"Bearer {token}"}).json()["business"] == "00000000-0000-4000-8000-000000000001"


def test_unknown_tour_is_an_rfc_9457_problem(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        response = client.get("/api/v1/tours/DEMO1")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == 404


def test_refuses_insecure_configuration():
    try:
        Settings.from_environment(
            {
                "VISITX_SECRET": "development-secret-with-at-least-thirty-two-characters",
                "VISITX_DEV_SIGN_IN": "1",
                "VISITX_DEBUG": "0",
            }
        )
    except ConfigurationError as error:
        assert "VISITX_DEV_SIGN_IN" in str(error)
    else:
        raise AssertionError("unsafe dev sign-in configuration was accepted")
