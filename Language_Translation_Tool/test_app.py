"""Offline tests for the Flask routes.

These tests do not call the internet. The translation function is replaced
with a fake result, so they check validation, status codes and error
messages reliably.
"""

import unittest
from unittest.mock import patch

import app as flask_app
from translator import (
    MAX_TEXT_LENGTH,
    RateLimitError,
    ServiceUnavailableError,
    TranslationTimeoutError,
)


class TranslationRouteTests(unittest.TestCase):
    def setUp(self):
        flask_app.app.config.update(TESTING=True)
        self.client = flask_app.app.test_client()

    def post_json(self, payload):
        return self.client.post("/translate", json=payload)

    def test_home_page_loads(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Language Translation Tool", response.data)
        self.assertIn(b'id="translateBtn"', response.data)
        self.assertIn(b'id="spinner"', response.data)
        self.assertIn(b'id="errorMessage"', response.data)
        self.assertIn(b'id="copyBtn"', response.data)

    def test_invalid_json_returns_clear_error(self):
        response = self.client.post(
            "/translate",
            data="this is not json",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid request", response.get_json()["error"])

    def test_missing_fields_are_rejected(self):
        response = self.post_json({})

        self.assertEqual(response.status_code, 400)
        self.assertIn("Please enter some text", response.get_json()["error"])

    def test_blank_text_is_rejected(self):
        response = self.post_json(
            {"text": "   ", "source": "en", "target": "es"}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Please enter some text", response.get_json()["error"])

    def test_non_string_text_is_rejected(self):
        response = self.post_json(
            {"text": 123, "source": "en", "target": "es"}
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_language_is_rejected(self):
        response = self.post_json(
            {"text": "Hello", "source": "en", "target": "xx"}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("valid source and target", response.get_json()["error"])

    def test_non_string_language_is_rejected(self):
        response = self.post_json(
            {"text": "Hello", "source": ["en"], "target": "es"}
        )

        self.assertEqual(response.status_code, 400)

    def test_text_over_limit_is_rejected(self):
        response = self.post_json(
            {
                "text": "a" * (MAX_TEXT_LENGTH + 1),
                "source": "en",
                "target": "es",
            }
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("too long", response.get_json()["error"])

    def test_oversized_request_body_returns_json_error(self):
        response = self.client.post(
            "/translate",
            data=b"x" * (70 * 1024),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 413)
        self.assertIn("too large", response.get_json()["error"])

    def test_same_language_returns_text_without_calling_provider(self):
        with patch("app.translate_text") as mocked_translate:
            response = self.post_json(
                {"text": "  Hello  ", "source": "en", "target": "en"}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["translated_text"], "Hello")
        mocked_translate.assert_not_called()

    def test_successful_translation(self):
        with patch("app.translate_text", return_value="Hola") as mocked_translate:
            response = self.post_json(
                {"text": "  Hello  ", "source": "en", "target": "es"}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["translated_text"], "Hola")
        mocked_translate.assert_called_once_with("Hello", "en", "es")

    def test_rate_limit_error_is_mapped_to_429(self):
        with patch("app.translate_text", side_effect=RateLimitError()):
            response = self.post_json(
                {"text": "Hello", "source": "en", "target": "es"}
            )

        self.assertEqual(response.status_code, 429)
        self.assertIn("Too many translation requests", response.get_json()["error"])

    def test_service_error_is_mapped_to_502(self):
        with patch("app.translate_text", side_effect=ServiceUnavailableError()):
            response = self.post_json(
                {"text": "Hello", "source": "en", "target": "es"}
            )

        self.assertEqual(response.status_code, 502)
        self.assertIn("could not be reached", response.get_json()["error"])

    def test_timeout_is_mapped_to_504(self):
        with patch("app.translate_text", side_effect=TranslationTimeoutError()):
            response = self.post_json(
                {"text": "Hello", "source": "en", "target": "es"}
            )

        self.assertEqual(response.status_code, 504)
        self.assertIn("took too long", response.get_json()["error"])

    def test_unexpected_error_does_not_leak_details(self):
        with patch("app.translate_text", side_effect=RuntimeError("secret detail")):
            response = self.post_json(
                {"text": "Hello", "source": "en", "target": "es"}
            )

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("secret detail", response.get_json()["error"])
        self.assertIn("Something went wrong", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
