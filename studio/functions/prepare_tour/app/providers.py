"""Text-AI providers for the prepare_tour Workpeg Function."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .prompts import SYSTEM_PROMPT, user_prompt


SIGN_TEXT_LIMIT = 149   # "under 150 characters"
OPTIONAL_TEXT = ("sensoryNote", "touchNote", "audioMore")


class ProviderError(RuntimeError):
    """A text provider did not produce valid accessible-stop JSON."""


def _sentences(source_text):
    found = re.split(r"(?<=[.!?])\s+", source_text.strip())
    return [sentence.strip() for sentence in found if sentence.strip()] or [source_text.strip()]


def _short_text(text, limit=180):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "."


def mock_stops(source_text):
    """Produce deterministic, valid draft stops without a provider key."""
    sentences = _sentences(source_text)
    count = min(8, max(3, min(len(sentences), 8)))
    groups = [[] for _ in range(count)]
    for index, sentence in enumerate(sentences):
        groups[index % count].append(sentence)
    first_words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*", source_text)
    fallback_title = " ".join(first_words[:4]) or "Tour stop"
    stops = []
    for index, group in enumerate(groups, start=1):
        text = " ".join(group).strip() or source_text.strip()
        title_words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*", text)
        title = " ".join(title_words[:6]) or fallback_title
        simple = _short_text(text, 140)
        stops.append(
            {
                "title": title,
                "text": text,
                "simpleText": simple,
                "pictureSteps": [
                    "Pause at this stop.",
                    "Look at the object or display in front of you.",
                    "Read or listen to the short description.",
                ],
                "audioDescription": "At stop %d, notice this display: %s"
                % (index, _short_text(text, 220)),
                "signText": _short_text(simple, SIGN_TEXT_LIMIT),
                "sensoryNote": "[SENSORY NOTE: noise, light or crowds here]",
                "touchNote": "[TOUCH NOTE: what may be touched here]",
                "audioMore": "",
            }
        )
    return stops


def validate(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("stops"), list):
        raise ProviderError("Text provider response must contain a stops list.")
    stops = payload["stops"]
    if not 3 <= len(stops) <= 8:
        raise ProviderError("Text provider must return 3 to 8 stops.")
    required = ("title", "text", "simpleText", "pictureSteps", "audioDescription")
    normalised = []
    for stop in stops:
        if not isinstance(stop, dict) or any(not isinstance(stop.get(key), str) or not stop[key].strip() for key in required if key != "pictureSteps"):
            raise ProviderError("Every generated stop must include non-empty text fields.")
        steps = stop.get("pictureSteps")
        if not isinstance(steps, list) or not 3 <= len(steps) <= 6 or any(not isinstance(step, str) or not step.strip() for step in steps):
            raise ProviderError("Every generated stop needs 3 to 6 picture steps.")
        sign_text = stop.get("signText")
        if not isinstance(sign_text, str) or not sign_text.strip() or len(sign_text.strip()) > SIGN_TEXT_LIMIT:
            raise ProviderError("Every generated stop needs a signText under 150 characters.")
        if any(not isinstance(stop.get(key, ""), str) for key in OPTIONAL_TEXT):
            raise ProviderError("sensoryNote, touchNote and audioMore must be text.")
        normalised.append(
            {
                "title": stop["title"].strip(),
                "text": stop["text"].strip(),
                "simpleText": stop["simpleText"].strip(),
                "pictureSteps": [step.strip() for step in steps],
                "audioDescription": stop["audioDescription"].strip(),
                "signText": sign_text.strip(),
                "sensoryNote": stop.get("sensoryNote", "").strip(),
                "touchNote": stop.get("touchNote", "").strip(),
                "audioMore": stop.get("audioMore", "").strip(),
            }
        )
    return normalised


def _request_json(url, headers, body):
    request = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ProviderError("Text provider request failed.") from error


def _openai(source_text):
    key = os.getenv("OPENAI_API_KEY", "")
    if not key:
        raise ProviderError("OPENAI_API_KEY is required for TEXT_AI_PROVIDER=openai.")
    response = _request_json(
        "https://api.openai.com/v1/chat/completions",
        {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        {
            "model": os.getenv("OPENAI_MODEL", "") or "gpt-4o-mini",
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt(source_text)},
            ],
        },
    )
    try:
        return json.loads(response["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise ProviderError("OpenAI returned no valid JSON content.") from error


def _anthropic(source_text):
    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key:
        raise ProviderError("ANTHROPIC_API_KEY is required for TEXT_AI_PROVIDER=anthropic.")
    response = _request_json(
        "https://api.anthropic.com/v1/messages",
        {"x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"},
        {
            "model": os.getenv("ANTHROPIC_MODEL", "") or "claude-haiku-5-5",
            "max_tokens": 3000,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": user_prompt(source_text)}],
        },
    )
    try:
        return json.loads(response["content"][0]["text"])
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise ProviderError("Anthropic returned no valid JSON content.") from error


def generate(source_text):
    """Generate valid stops, retrying a network/model failure once then using mock."""
    provider = os.getenv("TEXT_AI_PROVIDER", "mock").strip().lower()
    if provider == "mock":
        return validate({"stops": mock_stops(source_text)}), "mock"
    if provider == "workpeg":
        raise ProviderError("TEXT_AI_PROVIDER=workpeg is not enabled yet.")
    if provider not in ("anthropic", "openai"):
        raise ProviderError("TEXT_AI_PROVIDER must be mock, workpeg, anthropic, or openai.")
    call = _anthropic if provider == "anthropic" else _openai
    for _ in range(2):
        try:
            return validate(call(source_text)), provider
        except ProviderError:
            pass
    return validate({"stops": mock_stops(source_text)}), "mock-fallback"
