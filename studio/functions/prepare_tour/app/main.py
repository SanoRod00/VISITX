"""Prepare accessible draft stops after a VisitX tour is saved as processing."""

import hashlib
import json
import logging
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .providers import generate

API_BASE = "https://api.workpeg.com"
STOPS_TABLE_NAMESPACE = "visitx-stops"
TEST_TOKEN = "test-token"
PAGE_SIZE = 100
FALLBACK_WARNING = "AI unavailable, test stops used"


class PreparationError(RuntimeError):
    """A Tables API operation needed by the hook did not complete."""


class TablesApi:
    """Minimal Workpeg Tables API client scoped to one Function invocation."""

    def __init__(self, context):
        self.business = context.get("business", "")
        self.token = context.get("token", "")
        self.api_base = os.getenv("WORKPEG_API_BASE", API_BASE).rstrip("/")
        if not self.business or not self.token:
            raise PreparationError("This hook call has no Workpeg Tables API token.")

    def request(self, method, path, body=None):
        data = None
        headers = {"Authorization": "Bearer " + self.token}
        if body is not None:
            data = json.dumps(body, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(self.api_base + path, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=15) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as error:
            raise PreparationError("Tables API %s %s failed: %s" % (method, path, error.code)) from error
        except URLError as error:
            raise PreparationError("Tables API %s %s failed." % (method, path)) from error
        try:
            return json.loads(raw) if raw else {}
        except json.JSONDecodeError as error:
            raise PreparationError("Tables API returned invalid JSON.") from error

    def stops_table(self):
        tables = self.request("GET", "/v1/businesses/%s/tables/?%s" % (self.business, urlencode({"namespace": STOPS_TABLE_NAMESPACE})))
        for table in tables:
            if table.get("namespace") == STOPS_TABLE_NAMESPACE:
                return table
        raise PreparationError("The visitx-stops table was not found for this business.")

    def stop_refs(self, table_uuid):
        refs = set()
        offset = 0
        while True:
            rows = self.request("GET", "/v1/businesses/%s/tables/%s/rows/?%s" % (self.business, table_uuid, urlencode({"limit": PAGE_SIZE, "offset": offset})))
            for row in rows:
                ref = row.get("data", {}).get("ref")
                if isinstance(ref, str):
                    refs.add(ref)
            if len(rows) < PAGE_SIZE:
                return refs
            offset += len(rows)

    def add_stop(self, table_uuid, stop, position):
        return self.request("POST", "/v1/businesses/%s/tables/%s/rows/" % (self.business, table_uuid), {"data": stop, "position": position})

    def update_tour(self, table_uuid, row_id, data=None, metadata=None):
        body = {}
        if data is not None:
            body["data"] = data
        if metadata is not None:
            body["metadata"] = metadata
        return self.request("PATCH", "/v1/businesses/%s/tables/%s/rows/%s/" % (self.business, table_uuid, row_id), body)


def dry_run(context):
    return os.getenv("DRY_RUN", "false").strip().lower() in ("1", "true", "yes", "on") or context.get("token") == TEST_TOKEN


def tour_row_id(context):
    row = context.get("row", {})
    return row.get("id") if isinstance(row, dict) else None


def tour_table_uuid(context):
    table = context.get("table", {})
    return table.get("uuid", "") if isinstance(table, dict) else ""


def metadata_with(context, **values):
    current = context.get("metadata", {})
    metadata = dict(current) if isinstance(current, dict) else {}
    metadata.update(values)
    return metadata


def source_digest(source_text):
    return hashlib.sha256(source_text.encode("utf-8")).hexdigest()


def stop_data(tour, generated, index):
    return {
        "ref": "%s-draft-%d" % (tour["ref"], index),
        "tour_id": tour["ref"],
        "position": index,
        "title": generated["title"],
        "text": generated["text"],
        "simple_text": generated["simpleText"],
        "status": "draft",
        "picture_steps": generated["pictureSteps"],
        "audio_description": generated["audioDescription"],
        "sign_text": generated["signText"],
        "sensory_note": generated["sensoryNote"],
        "touch_note": generated["touchNote"],
        "audio_more": generated["audioMore"],
    }


def prepare_tour(context, payload):
    """Run only for a manually-set processing tour; own writes change it to review."""
    if payload.get("status") != "processing":
        return {"skipped": "tour is not processing"}
    source_text = payload.get("source_text", "")
    tour_ref = payload.get("ref", "")
    if not isinstance(source_text, str) or not source_text.strip() or not isinstance(tour_ref, str) or not tour_ref:
        return {"skipped": "processing tour needs ref and source_text"}
    source_text = source_text.strip()
    digest = source_digest(source_text)
    metadata = context.get("metadata", {})
    if isinstance(metadata, dict) and metadata.get("prepare_tour_input_hash") == digest:
        return {"skipped": "source text was already prepared"}
    if isinstance(metadata, dict) and metadata.get("prepare_tour_error"):
        return {"skipped": "prepare_tour_error is present; clear it before retrying"}

    offline = dry_run(context)
    try:
        generated, provider = generate(source_text)
        # The AI failed twice and mock stops stand in: say so, never hide it.
        warning = FALLBACK_WARNING if provider == "mock-fallback" else ""
        if warning:
            logging.warning("prepare_tour ref=%s: %s", tour_ref, warning)
        stops = [stop_data(payload, item, index) for index, item in enumerate(generated, start=1)]
        if offline:
            logging.warning("DRY_RUN prepare_tour ref=%s stops=%d provider=%s", tour_ref, len(stops), provider)
            return {"dry_run": True, "status": "processing", "provider": provider,
                    "warning": warning, "planned_stops": stops}

        row_id = tour_row_id(context)
        tours_table = tour_table_uuid(context)
        if row_id is None or not tours_table:
            raise PreparationError("A post-save hook needs its tour row id and table uuid.")
        api = TablesApi(context)
        stops_table = api.stops_table()
        existing = api.stop_refs(stops_table["uuid"])
        created = []
        for stop in stops:
            if stop["ref"] not in existing:
                api.add_stop(stops_table["uuid"], stop, stop["position"] * 1000)
                created.append(stop["ref"])
        review_tour = dict(payload)
        review_tour["status"] = "review"
        api.update_tour(tours_table, row_id, data=review_tour)
        api.update_tour(tours_table, row_id, metadata=metadata_with(
            context, prepare_tour_input_hash=digest, prepare_tour_error="",
            prepare_tour_warning=warning))
        return {"status": "review", "provider": provider, "warning": warning,
                "created": created, "reused": len(stops) - len(created)}
    except Exception as error:
        message = str(error)
        logging.exception("Tour preparation failed for %s", tour_ref)
        if not offline and tour_row_id(context) is not None and tour_table_uuid(context):
            try:
                TablesApi(context).update_tour(tour_table_uuid(context), tour_row_id(context), metadata=metadata_with(context, prepare_tour_error=message))
            except Exception:
                logging.exception("Could not record prepare_tour_error for %s", tour_ref)
        return {"status": "processing", "prepare_tour_error": message}


def main(context, payload):
    return prepare_tour(context, payload)
