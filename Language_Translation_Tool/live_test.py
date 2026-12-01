"""Live test against the real Google Translate endpoint.

This requires internet access and uses the provider's free quota. Run it
with:

    python live_test.py

It checks every direction between the five supported languages, then makes
one request through the Flask /translate route to test the full stack.
"""

import argparse
import json
import sys
import time

from app import app
from translator import LANGUAGES, translate_text

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SAMPLES = {
    "en": "Hello, how are you?",
    "ta": "வணக்கம், நீங்கள் எப்படி இருக்கிறீர்கள்?",
    "hi": "नमस्ते, आप कैसे हैं?",
    "fr": "Bonjour, comment allez-vous ?",
    "es": "Hola, ¿cómo estás?",
}


def printable(text):
    """Show non-ASCII text as \\u escapes so any console can display it."""
    if text.isascii():
        return text
    return text.encode("unicode_escape").decode("ascii")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--delay",
        type=float,
        default=1.2,
        help="Seconds to wait between provider requests (default: 1.2)",
    )
    parser.add_argument(
        "--output",
        default="",
        help="Optional path for a UTF-8 JSON result file",
    )
    args = parser.parse_args()

    results = []
    passed = 0
    total = 0

    for source in LANGUAGES:
        for target in LANGUAGES:
            if source == target:
                continue

            total += 1
            started = time.time()

            try:
                translated = translate_text(SAMPLES[source], source, target)
                ok = bool(translated and translated.strip())
                results.append(
                    {
                        "source": source,
                        "target": target,
                        "ok": ok,
                        "translated_text": translated,
                        "seconds": round(time.time() - started, 2),
                    }
                )

                if ok:
                    passed += 1
                    print(
                        f"[PASS] {source} -> {target} "
                        f"({time.time() - started:.2f}s): {printable(translated)}"
                    )
                else:
                    print(f"[FAIL] {source} -> {target}: empty translation")

            except Exception as error:
                results.append(
                    {
                        "source": source,
                        "target": target,
                        "ok": False,
                        "error": f"{type(error).__name__}: {error}",
                        "seconds": round(time.time() - started, 2),
                    }
                )
                print(f"[FAIL] {source} -> {target}: {type(error).__name__}: {error}")

            time.sleep(args.delay)

    print("\n--- Flask /translate integration check ---")
    integration_ok = False

    try:
        with app.test_client() as client:
            response = client.post(
                "/translate",
                json={
                    "text": SAMPLES["en"],
                    "source": "en",
                    "target": "ta",
                },
            )
            data = response.get_json()
            integration_ok = (
                response.status_code == 200
                and isinstance(data.get("translated_text"), str)
                and bool(data["translated_text"].strip())
            )
            print(
                f"HTTP {response.status_code}: "
                f"{printable(data.get('translated_text') or '')}"
            )
    except Exception as error:
        print(f"Flask integration failed: {type(error).__name__}: {error}")

    print(f"\nProvider pairs passed: {passed}/{total}")
    print(f"Flask /translate check: {'PASS' if integration_ok else 'FAIL'}")

    if args.output:
        with open(args.output, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "provider_pairs_passed": passed,
                    "provider_pairs_total": total,
                    "flask_integration_ok": integration_ok,
                    "results": results,
                },
                file,
                ensure_ascii=False,
                indent=2,
            )
        print(f"Results written to {args.output}")

    return 0 if passed == total and integration_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
