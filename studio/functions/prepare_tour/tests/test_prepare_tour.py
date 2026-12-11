"""prepare_tour writes draft stops with the new fields and never hides a fallback."""

import os
import unittest
from unittest.mock import patch

from app import main, providers

SOURCE = "The hall is large. The drum is old. The map is on the wall. Exits are behind you."
CONTEXT = {"business": "b", "token": "real", "row": {"id": 7}, "table": {"uuid": "tours"},
           "metadata": {}}


class FakeApi:
    last = None

    def __init__(self, context):
        self.added = []
        self.updates = []
        FakeApi.last = self

    def stops_table(self):
        return {"uuid": "stops"}

    def stop_refs(self, table_uuid):
        return set()

    def add_stop(self, table_uuid, stop, position):
        self.added.append(stop)

    def update_tour(self, table_uuid, row_id, data=None, metadata=None):
        self.updates.append({"data": data, "metadata": metadata})


class PrepareTourTests(unittest.TestCase):
    def run_hook(self, env):
        payload = {"ref": "hall-tour", "status": "processing", "source_text": SOURCE}
        with patch.dict(os.environ, env, clear=False), patch.object(main, "TablesApi", FakeApi):
            return main.prepare_tour(CONTEXT, payload), FakeApi.last

    def test_fallback_is_recorded(self):
        with patch.object(providers, "_request_json", side_effect=providers.ProviderError("down")):
            result, api = self.run_hook({"DRY_RUN": "false", "TEXT_AI_PROVIDER": "openai",
                                         "OPENAI_API_KEY": "test-key"})
        self.assertEqual(result["provider"], "mock-fallback")
        self.assertEqual(result["warning"], "AI unavailable, test stops used")
        metadata = api.updates[-1]["metadata"]
        self.assertEqual(metadata["prepare_tour_warning"], "AI unavailable, test stops used")
        self.assertEqual(api.updates[0]["data"]["status"], "review")

    def test_mock_run_clears_warning_and_has_no_markers(self):
        result, api = self.run_hook({"DRY_RUN": "false", "TEXT_AI_PROVIDER": "mock"})
        self.assertEqual(result["warning"], "")
        self.assertEqual(api.updates[-1]["metadata"]["prepare_tour_warning"], "")
        for stop in api.added:
            self.assertNotIn("marker_id", stop)
            for key in ("sign_text", "sensory_note", "touch_note", "audio_more"):
                self.assertIn(key, stop)
            self.assertLess(len(stop["sign_text"]), 150)

    def test_dry_run_shows_warning(self):
        with patch.object(providers, "_request_json", side_effect=providers.ProviderError("down")):
            result, _ = self.run_hook({"DRY_RUN": "true", "TEXT_AI_PROVIDER": "openai",
                                       "OPENAI_API_KEY": "test-key"})
        self.assertTrue(result["dry_run"])
        self.assertEqual(result["warning"], "AI unavailable, test stops used")
