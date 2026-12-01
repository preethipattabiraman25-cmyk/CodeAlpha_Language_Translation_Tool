"""Translation service for the Flask app.

The website uses Google Translate's public web endpoint. It does not need
an API key. For a large production website you would normally use Google
Cloud Translation (which does need credentials), but that is not required
for this project.

Only this module talks to the internet. Keeping it separate makes the
Flask routes easier to read and easier to test.
"""

from __future__ import annotations

import logging
import time
from typing import List

import requests

LOGGER = logging.getLogger(__name__)

# The five languages shown on the page. Google uses these same two-letter
# ISO codes, so no name conversion is needed.
LANGUAGES = {
    "en": "English",
    "ta": "Tamil",
    "hi": "Hindi",
    "fr": "French",
    "es": "Spanish",
}

GOOGLE_TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"

# (connect timeout, read timeout) in seconds. Without a timeout a broken
# connection can leave the Flask request waiting forever.
REQUEST_TIMEOUT = (4, 12)

# Google's free endpoint accepts about 5,000 characters per request. We
# allow 5,000 characters in the form but split very long text into chunks.
MAX_TEXT_LENGTH = 5000
MAX_CHUNK_LENGTH = 4500

MAX_ATTEMPTS = 3
RETRY_DELAYS = (1.0, 2.0)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


class TranslationError(Exception):
    """A problem that can be shown to the user in a friendly way."""

    user_message = "Translation failed. Please try again."
    status_code = 502

    def __init__(self, user_message: str | None = None):
        if user_message:
            self.user_message = user_message
        super().__init__(self.user_message)


class RateLimitError(TranslationError):
    """The provider is receiving too many requests."""

    user_message = (
        "Too many translation requests right now. "
        "Please wait a few seconds and try again."
    )
    status_code = 429


class ServiceUnavailableError(TranslationError):
    """The provider could not be reached or returned a server error."""

    user_message = (
        "The translation service could not be reached. "
        "Check your internet connection and try again."
    )
    status_code = 502


class TranslationTimeoutError(TranslationError):
    """The provider did not answer before the timeout."""

    user_message = (
        "The translation service took too long to respond. "
        "Please try again."
    )
    status_code = 504


class InvalidTranslationResponse(TranslationError):
    """The provider answered, but the answer was not usable."""

    user_message = (
        "The translation service returned an unexpected response. "
        "Please try again."
    )
    status_code = 502


def _split_text(text: str, limit: int = MAX_CHUNK_LENGTH) -> List[str]:
    """Split long text at natural boundaries.

    Google can translate long text, but keeping each request below the
    endpoint's limit makes the app more reliable. We prefer paragraph,
    sentence and word breaks so words are not cut in half.
    """
    if len(text) <= limit:
        return [text]

    separators = ("\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " ")
    chunks: List[str] = []
    remaining = text

    while len(remaining) > limit:
        window = remaining[:limit]
        best_cut = -1

        for separator in separators:
            position = window.rfind(separator)
            # Do not create a tiny chunk just because a separator was
            # found near the beginning of the window.
            if position >= limit // 2:
                best_cut = max(best_cut, position + len(separator))

        if best_cut <= 0:
            best_cut = limit

        chunks.append(remaining[:best_cut])
        remaining = remaining[best_cut:]

    if remaining:
        chunks.append(remaining)

    return chunks


def _extract_translation(payload) -> str:
    """Pull the translated text out of Google's nested JSON response."""
    try:
        segments = payload[0]
        if not isinstance(segments, list):
            raise TypeError("Missing translation segments")

        parts = []
        for segment in segments:
            if isinstance(segment, list) and segment and isinstance(segment[0], str):
                parts.append(segment[0])

        translated = "".join(parts).strip()
    except (TypeError, IndexError, KeyError) as error:
        raise InvalidTranslationResponse() from error

    if not translated:
        raise InvalidTranslationResponse()

    return translated


def _translate_chunk(text: str, source: str, target: str) -> str:
    """Translate one chunk, with retries for temporary provider errors."""
    payload = {
        "client": "gtx",
        "sl": source,
        "tl": target,
        "dt": "t",
        "q": text,
    }

    for attempt in range(MAX_ATTEMPTS):
        is_last_attempt = attempt == MAX_ATTEMPTS - 1

        try:
            response = requests.post(
                GOOGLE_TRANSLATE_URL,
                data=payload,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.Timeout as error:
            if is_last_attempt:
                raise TranslationTimeoutError() from error
            time.sleep(RETRY_DELAYS[attempt])
            continue
        except requests.RequestException as error:
            if is_last_attempt:
                raise ServiceUnavailableError() from error
            time.sleep(RETRY_DELAYS[attempt])
            continue

        if response.status_code == 429:
            if is_last_attempt:
                raise RateLimitError()
            time.sleep(RETRY_DELAYS[attempt])
            continue

        if 500 <= response.status_code < 600:
            if is_last_attempt:
                raise ServiceUnavailableError()
            time.sleep(RETRY_DELAYS[attempt])
            continue

        if response.status_code >= 400:
            LOGGER.warning(
                "Google Translate returned HTTP %s: %s",
                response.status_code,
                response.text[:200],
            )
            raise ServiceUnavailableError()

        try:
            data = response.json()
        except ValueError as error:
            raise InvalidTranslationResponse() from error

        return _extract_translation(data)

    # The loop always returns or raises, but keep a fallback for safety.
    raise ServiceUnavailableError()


def translate_text(text: str, source: str, target: str) -> str:
    """Translate text between any two supported languages."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Text to translate cannot be empty.")

    if source not in LANGUAGES or target not in LANGUAGES:
        raise ValueError("Unsupported language code.")

    text = text.strip()

    if source == target:
        return text

    chunks = _split_text(text)
    translated_parts: List[str] = []

    for index, chunk in enumerate(chunks):
        translated_chunk = _translate_chunk(chunk, source, target)

        # When a chunk was cut in the middle of a word, make sure the
        # translated pieces do not run together.
        if (
            index < len(chunks) - 1
            and not translated_chunk.endswith((" ", "\n"))
            and not chunks[index + 1].startswith((" ", "\n"))
        ):
            translated_chunk += " "

        translated_parts.append(translated_chunk)

    return "".join(translated_parts).strip()
