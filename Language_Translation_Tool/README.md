# Language Translation Tool

A small Flask website that translates text between **English, Tamil, Hindi,
French and Spanish** in every direction.

## What was wrong before

- The backend used `deep_translator.MyMemoryTranslator` with the language name
  `"tamil"`. MyMemory only knows `"tamil india"` / `"tamil sri lanka"`, so every
  Tamil request failed.
- MyMemory also has a **500-character** limit and uses community translation
  memory, which often gives poor or odd results.
- There was no timeout or retry, so a slow network became a generic
  "service unavailable" error.
- The frontend tried to parse JSON before checking whether the request
  succeeded. An HTML error page therefore appeared as a confusing JavaScript
  error.
- There was no real loading indicator, no copy button and no clear error area.

## How it works now

```
Browser (index.html + script.js)
        |
        |  POST /translate  {text, source, target}
        v
Flask route in app.py
        |
        v
translator.py
        |
        |  HTTPS request with timeout + retries
        v
Google Translate public web endpoint
```

`translator.py` uses Google Translate's public JSON endpoint. It does **not**
require an API key. It supports all five languages in both directions.
For a commercial deployment, use the official Google Cloud Translation API
(which needs credentials) or another paid provider.

## Setup

```powershell
# 1. (Optional but recommended) create a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install the packages
pip install -r requirements.txt

# 3. Start the website
python app.py
```

Then open <http://127.0.0.1:5000>.

The app needs an internet connection because translation happens online.

## Running the tests

Offline tests (no internet, no provider quota used):

```powershell
python -m unittest -v test_app test_translator
```

Live test against the real provider (uses internet and free quota):

```powershell
python live_test.py --output live_test_results.json
```

The live test checks all 20 direction pairs and one request through the Flask
route. It waits 1.2 seconds between requests to avoid triggering the provider's
rate limit. Non-ASCII results are printed as `\u` escapes so the Windows
console can display them.

## Project files

| File | Purpose |
| --- | --- |
| `app.py` | Flask routes, validation, JSON responses |
| `translator.py` | Google Translate request, retries, chunking, errors |
| `templates/index.html` | Page structure |
| `static/script.js` | Loading state, errors, copy button, swap |
| `static/style.css` | Existing design plus new states |
| `test_app.py` | Offline Flask route tests |
| `test_translator.py` | Offline translator tests |
| `live_test.py` | Optional real-provider test |

## Limitations

- **Machine translation is not perfect.** Names, idioms, slang and very short
  phrases can be translated incorrectly. Google Translate is generally more
  accurate than the previous community-memory provider, but it is still
  machine translation.
- **The free Google endpoint can rate-limit or change.** The app retries
  temporary failures and shows a clear message, but it cannot guarantee
  unlimited availability. A paid API key for Google Cloud Translation would be
  the production-grade solution.
- **The app needs internet access.** There is no offline fallback.
- **Your text is sent to Google Translate.** Do not type passwords, personal
  data or other sensitive information into the box.
- **Text is limited to 5,000 characters per request.** Longer text is split
  into chunks, but chunking can slightly reduce translation quality at the
  split points.
- **No authentication or usage limits.** Do not expose this development server
  directly to the public internet.
