"""Offline tests: mock output and recorded model-shaped responses only."""

import os
import unittest
from unittest.mock import patch

from app import providers


SOURCE = (
    "The museum introduces Rwanda's history. Photographs show the first gallery. "
    "Objects in the second gallery describe daily life. The final room invites reflection."
)

RECORDED_OPENAI_RESPONSE = {
    "choices": [
        {
            "message": {
                "content": '{"stops":[{"title":"Arrival","text":"Enter the museum.","simpleText":"Enter the museum.","pictureSteps":["Find the entrance.","Pause by the sign.","Enter slowly."],"audioDescription":"The entrance is ahead."},{"title":"Gallery one","text":"Look at photographs.","simpleText":"Look at photographs.","pictureSteps":["Stand by the wall.","Find the photographs.","Read the labels."],"audioDescription":"Photographs hang on the wall."},{"title":"Gallery two","text":"See daily-life objects.","simpleText":"See daily-life objects.","pictureSteps":["Walk to the case.","Look through the glass.","Read the object label."],"audioDescription":"Objects sit inside a glass case."}]}'
            }
        }
    ]
}


class ProviderTests(unittest.TestCase):
    def test_mock_is_deterministic_and_accessible(self):
        first, provider = providers.generate(SOURCE)
        second, again = providers.generate(SOURCE)
        self.assertEqual(provider, "mock")
        self.assertEqual(again, "mock")
        self.assertEqual(first, second)
        self.assertGreaterEqual(len(first), 3)
        self.assertLessEqual(len(first), 8)
        self.assertTrue(all(len(stop["pictureSteps"]) == 3 for stop in first))

    def test_recorded_openai_json_is_validated(self):
        with patch.dict(os.environ, {"TEXT_AI_PROVIDER": "openai", "OPENAI_API_KEY": "test-key"}, clear=False), patch.object(providers, "_request_json", return_value=RECORDED_OPENAI_RESPONSE):
            stops, provider = providers.generate(SOURCE)
        self.assertEqual(provider, "openai")
        self.assertEqual(stops[0]["title"], "Arrival")

    def test_invalid_model_response_retries_then_uses_mock(self):
        invalid = {"choices": [{"message": {"content": '{"stops": []}'}}]}
        with patch.dict(os.environ, {"TEXT_AI_PROVIDER": "openai", "OPENAI_API_KEY": "test-key"}, clear=False), patch.object(providers, "_request_json", return_value=invalid) as call:
            stops, provider = providers.generate(SOURCE)
        self.assertEqual(call.call_count, 2)
        self.assertEqual(provider, "mock-fallback")
        self.assertGreaterEqual(len(stops), 3)
