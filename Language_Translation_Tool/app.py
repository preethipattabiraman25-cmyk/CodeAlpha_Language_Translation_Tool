"""Flask application for the Language Translation Tool."""

import logging
import os

from flask import Flask, jsonify, render_template, request

from translator import (
    LANGUAGES,
    MAX_TEXT_LENGTH,
    TranslationError,
    translate_text,
)

app = Flask(__name__)

# A normal request is small. This stops very large bodies from being read.
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@app.errorhandler(413)
def request_too_large(error):
    return jsonify(
        {"error": "The request is too large. Please shorten the text and try again."}
    ), 413


@app.route("/")
def home():
    return render_template(
        "index.html",
        languages=LANGUAGES,
        max_length=MAX_TEXT_LENGTH,
    )


@app.route("/translate", methods=["POST"])
def translate():
    # silent=True means invalid or missing JSON does not crash Flask.
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify(
            {"error": "Invalid request. Please send JSON with text, source and target."}
        ), 400

    text = data.get("text")
    source = data.get("source")
    target = data.get("target")

    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "Please enter some text to translate."}), 400

    if (
        not isinstance(source, str)
        or not isinstance(target, str)
        or source not in LANGUAGES
        or target not in LANGUAGES
    ):
        return jsonify(
            {"error": "Please choose a valid source and target language."}
        ), 400

    text = text.strip()

    if len(text) > MAX_TEXT_LENGTH:
        return jsonify(
            {
                "error": (
                    f"Text is too long. Please limit it to "
                    f"{MAX_TEXT_LENGTH:,} characters."
                )
            }
        ), 400

    if source == target:
        return jsonify(
            {
                "translated_text": text,
                "source": source,
                "target": target,
            }
        )

    try:
        translated_text = translate_text(text, source, target)
    except TranslationError as error:
        # These are expected provider problems. Log a short warning and
        # return a message that the user can understand.
        app.logger.warning(
            "Translation failed (%s -> %s): %s",
            source,
            target,
            error.user_message,
        )
        return jsonify({"error": error.user_message}), error.status_code
    except Exception:
        # Never show a Python traceback to the browser.
        app.logger.exception("Unexpected error while translating")
        return jsonify(
            {"error": "Something went wrong on the server. Please try again."}
        ), 500

    return jsonify(
        {
            "translated_text": translated_text,
            "source": source,
            "target": target,
        }
    )


if __name__ == "__main__":
    # debug=True is convenient while learning. Turn it off before putting
    # the app on a public server.
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(host="127.0.0.1", port=5000, debug=debug)
