# ALPHA AI 6.0

A Persian-first chat application built with Python's standard library. It uses
`http.server` for the web server, SQLite for persistent conversation memory,
and Groq's OpenAI-compatible chat completions API for model responses.

## Run

Requires Python 3.9 or newer. No third-party Python packages are needed.

```sh
python server.py
```

The app listens on `0.0.0.0:8765` by default. Set `PORT` to change the port.
Configure `GROQ_API_KEY` in the environment or in a local `.env` file next to
`engine.py`. The optional `GROQ_MODEL` variable defaults to
`openai/gpt-oss-20b`. Keep `.env` private; it is excluded from version control.

The SQLite database (`alpha_memory.db`) is created beside the application.
`GET /health` provides a JSON health status. The local chat commands are:

- `یادداشت <متن>` — save a note
- `حافظه` — show the 10 most recent notes
- `وضعیت` — show model, memory, core, and message-count status

## Android app

A native Android client is in [`android-app`](android-app/README.md). It calls
the `/chat` API over HTTPS and never contains the Groq key. The Python server
must be deployed behind HTTPS before configuring a release build. Do not expose
the current unauthenticated chat endpoint directly to the internet without
upstream rate limits, quotas, and monitoring; requests to the API can incur
provider charges. The included CI build is unsigned and is not ready for Play
Console upload.

For signed delivery, configure the five owner-managed GitHub Actions secrets
and use `.github/workflows/android-release.yml`. It checks the live HTTPS
backend, restores the existing upload keystore only in temporary runner
storage, runs tests, verifies the APK/AAB signatures and shared certificate,
and uploads the signed outputs. A successful `v6.0.0` tag build also creates a
GitHub Release. It does not publish to Google Play; that requires the owner's
Play Console credentials and explicit approval. See
[`android-app/SIGNING.fa.md`](android-app/SIGNING.fa.md) for the Persian owner
setup guide.
