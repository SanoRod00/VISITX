"""Generate VisitX stop media from a ``visitx-stops`` post-save hook.

Workpeg supplies a short-lived Tables API token for each call. This function
uses that token only while handling its invocation and never logs or stores it.
"""

import hashlib
import json
import logging
import os
import re
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import signapse

API_BASE = "https://api.workpeg.com"
MEDIA_TABLE_NAMESPACE = "visitx-media"
STOPS_TABLE_NAMESPACE = "visitx-stops"
TOURS_TABLE_NAMESPACE = "visitx-tours"
TEST_TOKEN = "test-token"
PAGE_SIZE = 100


class GenerationError(RuntimeError):
    """A provider or Workpeg Tables API operation did not complete."""


class TablesApi:
    """Minimal Tables API client for one Workpeg hook invocation."""

    def __init__(self, context):
        self.business = context.get("business", "")
        self.token = context.get("token", "")
        self.api_base = os.getenv("WORKPEG_API_BASE", API_BASE).rstrip("/")
        if self.business == "" or self.token == "":
            raise GenerationError("This hook call has no Workpeg Tables API token.")

    def request(self, method, path, body=None):
        data = None
        headers = {"Authorization": f"Bearer {self.token}"}
        if body is not None:
            data = json.dumps(body, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(
            f"{self.api_base}{path}", data=data, headers=headers, method=method
        )
        try:
            with urlopen(request, timeout=15) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as error:
            detail = error.read().decode("utf-8", "replace")
            raise GenerationError(
                f"Tables API {method} {path} failed: {error.code} {detail}"
            ) from error
        except URLError as error:
            raise GenerationError(
                f"Tables API {method} {path} failed: {error.reason}"
            ) from error
        if raw == "":
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as error:
            raise GenerationError(
                f"Tables API {method} {path} returned invalid JSON."
            ) from error

    def media_table(self):
        query = urlencode({"namespace": MEDIA_TABLE_NAMESPACE})
        tables = self.request(
            "GET", f"/v1/businesses/{self.business}/tables/?{query}"
        )
        for table in tables:
            if table.get("namespace") == MEDIA_TABLE_NAMESPACE:
                return table
        raise GenerationError("The visitx-media table was not found for this business.")

    def tour_sign_language(self, tour_ref):
        """The sign_language of the visitx-tours row whose ref is tour_ref,
        or "" when there is no such row or it has none."""
        query = urlencode({"namespace": TOURS_TABLE_NAMESPACE})
        tables = self.request(
            "GET", f"/v1/businesses/{self.business}/tables/?{query}"
        )
        table = next(
            (t for t in tables if t.get("namespace") == TOURS_TABLE_NAMESPACE), None
        )
        if table is None or tour_ref == "":
            return ""
        offset = 0
        while True:
            query = urlencode({"limit": PAGE_SIZE, "offset": offset})
            rows = self.request(
                "GET",
                f"/v1/businesses/{self.business}/tables/{table['uuid']}/rows/?{query}",
            )
            for row in rows:
                row_data = row.get("data", {})
                if row_data.get("ref") == tour_ref:
                    return row_data.get("sign_language") or ""
            if len(rows) < PAGE_SIZE:
                return ""
            offset += len(rows)

    def cached_media(self, table_uuid, stop_ref, media_format, digest):
        """Find a cached asset and whether this stop already references it."""
        offset = 0
        cached_asset = None
        while True:
            query = urlencode({"limit": PAGE_SIZE, "offset": offset})
            rows = self.request(
                "GET",
                f"/v1/businesses/{self.business}/tables/{table_uuid}/rows/?{query}",
            )
            for row in rows:
                row_data = row.get("data", {})
                if row_data.get("cache_hash") == digest:
                    if (
                        row_data.get("stop_id") == stop_ref
                        and row_data.get("format") == media_format
                    ):
                        return row_data, True
                    cached_asset = row_data
            if len(rows) < PAGE_SIZE:
                return cached_asset, False
            offset += len(rows)

    def add_media(self, table_uuid, media):
        return self.request(
            "POST",
            f"/v1/businesses/{self.business}/tables/{table_uuid}/rows/",
            {"data": media, "position": 1000},
        )

    def update_stop_data(self, table_uuid, row_id, row_data):
        return self.request(
            "PATCH",
            f"/v1/businesses/{self.business}/tables/{table_uuid}/rows/{row_id}/",
            {"data": row_data},
        )

    def update_stop_metadata(self, table_uuid, row_id, metadata):
        return self.request(
            "PATCH",
            f"/v1/businesses/{self.business}/tables/{table_uuid}/rows/{row_id}/",
            {"metadata": metadata},
        )


def is_dry_run(context):
    """The SDK's offline function test always gets the sentinel test token."""
    configured = os.getenv("DRY_RUN", "false").strip().lower()
    return configured in ("1", "true", "yes", "on") or context.get("token") == TEST_TOKEN


def cache_key(media_format, language, voice, text):
    source = "\x00".join((media_format, language, voice, text))
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def for_visitors(text):
    """Text fit for visitors: drops each sentence that is a writer's note
    ("CHECK: ...") or still holds a placeholder ("[EXIT LOCATION]"), so neither
    is ever signed or spoken. Text without either is returned unchanged, so
    its cache key, and the clip already made from it, stay the same."""
    text = str(text or "")
    if "CHECK:" not in text and "[" not in text:
        return text
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(s for s in sentences if s and not s.startswith("CHECK:") and "[" not in s)


def sign_language_of(value):
    """A tour's sign_language as it keys media: trimmed, lower case, and
    DEFAULT_SIGN_LANGUAGE ("asl") when missing or blank, so the DEMO1 clips
    made with cache_key("sign", "asl", ...) keep their names."""
    text = str(value or "").strip().lower()
    return text or (os.getenv("DEFAULT_SIGN_LANGUAGE", "asl").strip().lower() or "asl")


def media_base_url():
    return os.getenv("MEDIA_BASE_URL", "https://media.invalid/visitx").rstrip("/")


def mock_media_url(media_format, digest, suffix):
    return f"{media_base_url()}/mock/{media_format}/{digest}.{suffix}"


def sign_media(stop, language):
    provider = os.getenv("SIGN_PROVIDER", "mock").strip().lower()
    # sign_text, when the stop has one, is what is signed (docs/SPEC.md).
    text = for_visitors(stop.get("sign_text", "")) or for_visitors(stop.get("text", ""))
    voice = f"sign:{provider}"
    digest = cache_key("sign", language, voice, text)
    if provider == "mock":
        return {
            "format": "sign",
            "cache_hash": digest,
            "url": mock_media_url("sign", digest, "mp4"),
            "bytes": 0,
        }
    if provider == "upload":
        url = stop.get("sign_url", "")
        if url == "":
            raise GenerationError("SIGN_PROVIDER=upload needs a sign_url on the approved stop.")
        return {"format": "sign", "cache_hash": digest, "url": url, "bytes": 0}
    if provider == "signapse":
        return {
            "format": "sign",
            "cache_hash": digest,
            "url": f"{media_base_url()}/sign/{digest}.mp4",
            "bytes": 0,
            "provider": "signapse",
            "content": text,
        }
    if provider == "signvrse":
        raise GenerationError("SIGN_PROVIDER=signvrse is not enabled yet.")
    raise GenerationError("SIGN_PROVIDER must be mock, upload, signapse, or signvrse.")


def audio_media(stop, language):
    provider = os.getenv("TTS_PROVIDER", "mock").strip().lower()
    voice = os.getenv("TTS_VOICE", "mock-en-US").strip()
    text = for_visitors(stop.get("audio_description", "")) or for_visitors(stop.get("text", ""))
    digest = cache_key("audio", language, voice, text)
    if provider != "mock":
        raise GenerationError("Only TTS_PROVIDER=mock is implemented until a TTS provider is approved.")
    return {
        "format": "audio",
        "cache_hash": digest,
        "url": mock_media_url("audio", digest, "mp3"),
        "bytes": 0,
    }


def picture_media(stop, language):
    steps = stop.get("picture_steps", [])
    if not isinstance(steps, list) or len(steps) == 0:
        raise GenerationError("An approved stop needs at least one picture_steps entry.")
    text = json.dumps(steps, ensure_ascii=False, separators=(",", ":"))
    digest = cache_key("picture", language, "steps-v1", text)
    return {
        "format": "picture",
        "cache_hash": digest,
        "url": mock_media_url("picture", digest, "json"),
        "bytes": len(text.encode("utf-8")),
    }


def planned_media(stop, language):
    return [sign_media(stop, language), audio_media(stop, language), picture_media(stop, language)]


def materialize_media(media):
    """Call an external provider only after cache lookup says it is needed."""
    if media.get("provider") != "signapse":
        return media
    try:
        result = signapse.generate(media["content"])
    except signapse.SignapseError as error:
        raise GenerationError(str(error)) from error
    if result.url == "":
        raise GenerationError(
            "Signapse returned video bytes, but this Function has no media upload path; "
            "configure Signapse URL delivery or generate the demo clip with scripts/make_demo_clips.py."
        )
    materialized = dict(media)
    materialized["url"] = result.url
    materialized.pop("provider", None)
    materialized.pop("content", None)
    return materialized


def media_row(stop_ref, media, cached_asset=None):
    digest = media["cache_hash"]
    url = cached_asset.get("url", media["url"]) if cached_asset else media["url"]
    bytes_count = cached_asset.get("bytes", media["bytes"]) if cached_asset else media["bytes"]
    return {
        "ref": f"{stop_ref}-{media['format']}-{digest[:16]}",
        "stop_id": stop_ref,
        "format": media["format"],
        "url": url,
        "cache_hash": digest,
        "bytes": bytes_count,
        "created_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }


def stop_row_id(context):
    row = context.get("row", {})
    return row.get("id") if isinstance(row, dict) else None


def stop_table_uuid(context):
    table = context.get("table", {})
    return table.get("uuid", "") if isinstance(table, dict) else ""


def merged_metadata(context, message):
    current = context.get("metadata", {})
    metadata = dict(current) if isinstance(current, dict) else {}
    metadata["generation_error"] = message
    return metadata


def has_generation_error(context):
    metadata = context.get("metadata", {})
    return isinstance(metadata, dict) and metadata.get("generation_error", "") != ""


def generate_stop(context, payload):
    """Generate or reuse media after an approved VisitX stop is saved."""
    if payload.get("status") != "approved":
        return {"skipped": "stop is not approved"}

    table = context.get("table", {})
    namespace = table.get("namespace", "") if isinstance(table, dict) else ""
    if namespace not in ("", STOPS_TABLE_NAMESPACE) and context.get("token") != TEST_TOKEN:
        return {"skipped": "row is not from visitx-stops"}
    if has_generation_error(context):
        return {"skipped": "generation_error is present; clear it before retrying"}

    stop_ref = payload.get("ref", "")
    text = payload.get("text", "")
    if stop_ref == "" or text == "":
        return {"skipped": "approved stop needs ref and text"}

    dry_run = is_dry_run(context)
    try:
        # The tour's sign language keys the media (docs/SPEC.md): asl for
        # DEMO1, bsl for HACK1. The offline test token reads no table.
        language = payload.get("sign_language", "")
        if language == "" and context.get("token") != TEST_TOKEN:
            language = TablesApi(context).tour_sign_language(payload.get("tour_id", ""))
        language = sign_language_of(language)
        planned = planned_media(payload, language)
        if dry_run:
            logging.warning(
                "DRY_RUN generate_stop ref=%s formats=%s",
                stop_ref,
                [item["format"] for item in planned],
            )
            return {
                "dry_run": True,
                "status": "approved",
                "planned": [media_row(stop_ref, item) for item in planned],
            }

        if os.getenv("MEDIA_BASE_URL", "").strip() == "":
            raise GenerationError("MEDIA_BASE_URL is required outside DRY_RUN mode.")
        row_id = stop_row_id(context)
        stops_table = stop_table_uuid(context)
        if row_id is None or stops_table == "":
            raise GenerationError("A post-save hook needs its stop row id and table uuid.")

        api = TablesApi(context)
        media_table = api.media_table()
        created = []
        reused = []
        for item in planned:
            cached_asset, attached_to_stop = api.cached_media(
                media_table["uuid"], stop_ref, item["format"], item["cache_hash"]
            )
            if attached_to_stop:
                reused.append(item["format"])
                logging.info("Reused attached %s cache %s", item["format"], item["cache_hash"])
            else:
                materialized = materialize_media(item) if cached_asset is None else item
                api.add_media(media_table["uuid"], media_row(stop_ref, materialized, cached_asset))
                if cached_asset is None:
                    created.append(item["format"])
                    logging.info("Created %s media cache %s", item["format"], item["cache_hash"])
                else:
                    reused.append(item["format"])
                    logging.info("Attached cached %s media %s", item["format"], item["cache_hash"])

        ready_stop = dict(payload)
        ready_stop["status"] = "ready"
        api.update_stop_data(stops_table, row_id, ready_stop)
        api.update_stop_metadata(stops_table, row_id, merged_metadata(context, ""))
        return {"status": "ready", "created": created, "reused": reused}
    except Exception as error:
        message = str(error)
        logging.exception("Stop media generation failed for %s", stop_ref)
        if not dry_run and stop_row_id(context) is not None and stop_table_uuid(context) != "":
            try:
                TablesApi(context).update_stop_metadata(
                    stop_table_uuid(context), stop_row_id(context), merged_metadata(context, message)
                )
            except Exception:
                logging.exception("Could not record generation_error for %s", stop_ref)
        return {"status": "approved", "generation_error": message}


def main(context, payload):
    """Workpeg entrypoint configured as ``app.main:main``."""
    return generate_stop(context, payload)
