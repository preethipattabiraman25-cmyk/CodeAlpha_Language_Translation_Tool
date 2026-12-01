"""Offline tests for translator.py.

The real HTTP call is replaced with fake responses, so these tests run
without internet access and without using the provider's quota.
"""

import unittest
from unittest.mock import call, patch

import requests

import translator


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def google_payload(text):
    return [[[text, "source", None, None, 3]], None, "en"]


class SplitTextTests(unittest.TestCase):
    def test_short_text_is_not_split(self):
        self.assertEqual(translator._split_text("Hello", 100), ["Hello"])

    def test_long_text_is_split_and_preserved(self):
        text = ("This is a sentence. " * 600).strip()
        chunks = translator._split_text(text, 500)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 500 for chunk in chunks))
        self.assertEqual("".join(chunks), text)

    def test_text_without_spaces_is_hard_split(self):
        text = "a" * 1000
        chunks = translator._split_text(text, 300)

        self.assertEqual("".join(chunks), text)
        self.assertTrue(all(len(chunk) <= 300 for chunk in chunks))


class TranslateTextTests(unittest.TestCase):
    def test_empty_text_raises_value_error(self):
        with self.assertRaises(ValueError):
            translator.translate_text("   ", "en", "es")

    def test_unsupported_language_raises_value_error(self):
        with self.assertRaises(ValueError):
            translator.translate_text("Hello", "en", "xx")

    def test_same_language_returns_input_without_http_call(self):
        with patch("translator.requests.post") as mocked_post:
            result = translator.translate_text("Hello", "en", "en")

        self.assertEqual(result, "Hello")
        mocked_post.assert_not_called()

    def test_successful_response_is_parsed(self):
        response = FakeResponse(200, google_payload("Hola"))

        with patch("translator.requests.post", return_value=response) as mocked_post:
            result = translator.translate_text("Hello", "en", "es")

        self.assertEqual(result, "Hola")
        mocked_post.assert_called_once()
        _, kwargs = mocked_post.call_args
        self.assertEqual(kwargs["timeout"], translator.REQUEST_TIMEOUT)
        self.assertEqual(kwargs["data"]["sl"], "en")
        self.assertEqual(kwargs["data"]["tl"], "es")

    def test_multiple_segments_are_joined(self):
        payload = [
            [
                ["Hello\n", "Hello\n", None, None, 3],
                ["how are you?", "how are you?", None, None, 3],
            ],
            None,
            "en",
        ]

        with patch("translator.requests.post", return_value=FakeResponse(200, payload)):
            result = translator.translate_text("Hello\nhow are you?", "en", "es")

        self.assertEqual(result, "Hello\nhow are you?")

    def test_retries_after_rate_limit(self):
        responses = [
            FakeResponse(429),
            FakeResponse(200, google_payload("Hola")),
        ]

        with patch(
            "translator.requests.post", side_effect=responses
        ) as mocked_post, patch("translator.time.sleep") as mocked_sleep:
            result = translator.translate_text("Hello", "en", "es")

        self.assertEqual(result, "Hola")
        self.assertEqual(mocked_post.call_count, 2)
        mocked_sleep.assert_called_once_with(translator.RETRY_DELAYS[0])

    def test_rate_limit_after_all_retries(self):
        with patch(
            "translator.requests.post", return_value=FakeResponse(429)
        ) as mocked_post, patch("translator.time.sleep"):
            with self.assertRaises(translator.RateLimitError):
                translator.translate_text("Hello", "en", "es")

        self.assertEqual(mocked_post.call_count, translator.MAX_ATTEMPTS)

    def test_timeout_after_all_retries(self):
        with patch(
            "translator.requests.post", side_effect=requests.Timeout("slow")
        ) as mocked_post, patch("translator.time.sleep"):
            with self.assertRaises(translator.TranslationTimeoutError):
                translator.translate_text("Hello", "en", "es")

        self.assertEqual(mocked_post.call_count, translator.MAX_ATTEMPTS)

    def test_connection_error_after_all_retries(self):
        with patch(
            "translator.requests.post",
            side_effect=requests.ConnectionError("offline"),
        ) as mocked_post, patch("translator.time.sleep"):
            with self.assertRaises(translator.ServiceUnavailableError):
                translator.translate_text("Hello", "en", "es")

        self.assertEqual(mocked_post.call_count, translator.MAX_ATTEMPTS)

    def test_server_error_is_mapped_to_service_unavailable(self):
        with patch(
            "translator.requests.post", return_value=FakeResponse(503)
        ) as mocked_post, patch("translator.time.sleep"):
            with self.assertRaises(translator.ServiceUnavailableError):
                translator.translate_text("Hello", "en", "es")

        self.assertEqual(mocked_post.call_count, translator.MAX_ATTEMPTS)

    def test_malformed_json_raises_invalid_response(self):
        response = FakeResponse(200, ValueError("not json"))

        with patch("translator.requests.post", return_value=response):
            with self.assertRaises(translator.InvalidTranslationResponse):
                translator.translate_text("Hello", "en", "es")

    def test_empty_translation_raises_invalid_response(self):
        response = FakeResponse(200, [[], None, "en"])

        with patch("translator.requests.post", return_value=response):
            with self.assertRaises(translator.InvalidTranslationResponse):
                translator.translate_text("Hello", "en", "es")

    def test_long_text_calls_provider_for_each_chunk(self):
        text = "word " * 2000

        with patch(
            "translator._translate_chunk", side_effect=lambda chunk, source, target: chunk
        ) as mocked_chunk:
            result = translator.translate_text(text, "en", "es")

        self.assertGreater(mocked_chunk.call_count, 1)
        self.assertEqual(result, text.strip())
        first_call = mocked_chunk.call_args_list[0]
        self.assertEqual(first_call, call(translator._split_text(text)[0], "en", "es"))


if __name__ == "__main__":
    unittest.main()
