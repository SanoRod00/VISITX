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
