"""CHECK notes and [PLACEHOLDER] sentences are never signed or spoken."""

from app.main import audio_media, cache_key, for_visitors, sign_media


def test_clean_text_is_unchanged():
    text = "You are in the hall.  The guide stands in front."
    assert for_visitors(text) == text


def test_notes_and_placeholders_are_dropped():
    text = "The map hangs on a wall. CHECK: say which wall. The exit is [EXIT]. Stay calm!"
    assert for_visitors(text) == "The map hangs on a wall. Stay calm!"
    assert for_visitors(None) == ""


def test_sign_skips_placeholder_sentences(monkeypatch):
    monkeypatch.setenv("SIGN_PROVIDER", "signapse")
    got = sign_media({"text": "This is the stage. The judges sit at [JUDGES]."}, "asl")
    assert got["content"] == "This is the stage."
    assert got["cache_hash"] == cache_key("sign", "asl", "sign:signapse", "This is the stage.")


def test_audio_falls_back_to_text_when_description_is_only_notes(monkeypatch):
    monkeypatch.setenv("TTS_PROVIDER", "mock")
    monkeypatch.setenv("TTS_VOICE", "mock-en-US")
    got = audio_media({"audio_description": "CHECK: describe the hall.", "text": "Welcome."}, "asl")
    assert got["cache_hash"] == cache_key("audio", "asl", "mock-en-US", "Welcome.")
