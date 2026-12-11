"""sign_text, when present, is what is signed and keys the sign media."""

from app.main import cache_key, sign_media


def test_sign_text_replaces_text(monkeypatch):
    monkeypatch.setenv("SIGN_PROVIDER", "mock")
    stop = {"text": "The guide's words.", "sign_text": "Words for signing."}
    got = sign_media(stop, "asl")
    assert got["cache_hash"] == cache_key("sign", "asl", "sign:mock", "Words for signing.")


def test_empty_sign_text_uses_text(monkeypatch):
    monkeypatch.setenv("SIGN_PROVIDER", "signapse")
    got = sign_media({"text": "The guide's words.", "sign_text": ""}, "asl")
    assert got["cache_hash"] == cache_key("sign", "asl", "sign:signapse", "The guide's words.")
    assert got["content"] == "The guide's words."


def test_tour_sign_language_keys_media(monkeypatch):
    """A stop of a bsl tour is keyed with bsl, read from visitx-tours."""
    from app import main

    calls = []

    def fake_request(self, method, path, body=None):
        calls.append(path)
        if "/tables/?" in path:
            return [{"namespace": "visitx-tours", "uuid": "tours-uuid"}]
        return [{"data": {"ref": "museum-highlights", "sign_language": "asl"}},
                {"data": {"ref": "hackathon-room-tour", "sign_language": "bsl"}}]

    monkeypatch.setattr(main.TablesApi, "request", fake_request)
    monkeypatch.setenv("DRY_RUN", "true")
    monkeypatch.setenv("SIGN_PROVIDER", "mock")
    stop = {"ref": "hackathon-room-tour-1", "tour_id": "hackathon-room-tour",
            "status": "approved", "text": "Welcome.", "sign_text": "Welcome, signed.",
            "picture_steps": ["Look"]}
    got = main.generate_stop({"business": "b", "token": "real"}, stop)
    sign = next(item for item in got["planned"] if item["format"] == "sign")
    assert sign["cache_hash"] == main.cache_key("sign", "bsl", "sign:mock", "Welcome, signed.")
    assert any("tours-uuid" in path for path in calls)


def test_blank_tour_language_is_asl(monkeypatch):
    """A DEMO1 row with no, blank or upper-case sign_language keys as asl."""
    from app import main

    monkeypatch.delenv("DEFAULT_SIGN_LANGUAGE", raising=False)
    for value in (None, "", "  ", "ASL", " asl "):
        assert main.sign_language_of(value) == "asl"
    assert main.sign_language_of("BSL") == "bsl"
