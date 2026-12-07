# USP Cyber Lab
**Made By:** Ali Mushar

## Files
- `app.py` — Flask API and SQLite storage
- `index.html`, `style.css`, `script.js` — browser interface
- `logo.png` — lab logo
- `private_answers.example.json` — template for local, private answer configuration
- `requirements.txt` — pinned Python dependencies
- `Procfile` — Gunicorn command for supported hosting platforms

## Configure secrets

The app intentionally refuses to start unless its secrets are configured. Do not put real values in tracked files.

1. Copy `private_answers.example.json` to `private_answers.json` and replace every placeholder with the accepted answer(s). Use a string or an array of strings for each question. The t2q1 and t3q3 answers must match the flags configured below.
2. Keep `private_answers.json` out of Git. `.gitignore` excludes it.
3. Configure these environment variables in the hosting provider's secret/settings panel:
   - `FLASK_SECRET_KEY` — a long, random signing key
   - `LAB_ANSWERS_JSON` — the complete JSON object from `private_answers.json`
   - `SQLI_FLAG` and `SOC_FLAG` — the lab flags
   - `DB_PATH` — a path on persistent storage
   - `SESSION_COOKIE_SECURE=true` when HTTPS is enabled
   - `TRUSTED_PROXY_COUNT` — only the exact count of trusted proxies; leave at `0` unless the host's proxy chain is known and sanitizes forwarded headers

For local development in PowerShell, after creating the private answers file:

```powershell
$env:FLASK_SECRET_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
$env:LAB_ANSWERS_JSON = Get-Content .\private_answers.json -Raw
$env:SQLI_FLAG = "choose-a-private-lab-flag"
$env:SOC_FLAG = "choose-another-private-lab-flag"
$env:SESSION_COOKIE_SECURE = "false"
```

Set the same values through the hosting provider's secret manager for deployment. Never commit secrets, local answer files, or SQLite database files.

## Run locally

```powershell
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

Run the focused backend tests with:

```powershell
python -m unittest test_app
```

## Deployment notes

This is an intentionally fictional, unauthenticated training lab—not an account system. Scores are bound to a signed browser session, while player names are public display labels; use a pseudonym, not your real name. Use HTTPS, configure a stable `FLASK_SECRET_KEY`, and use persistent storage for `DB_PATH`. The simulated SQL and SOC missions must not be connected to real systems.

Scores from the previous username-based storage are not imported because their ownership cannot be verified.
