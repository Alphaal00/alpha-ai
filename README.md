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

## Authentication setup

The Android client, web client, and chat API use Supabase Auth for account
creation, email verification, login, access/refresh sessions, password
recovery, and logout.
The backend never stores passwords; Supabase owns password hashing and email
verification. Chat messages and notes are scoped to the verified Supabase user
ID in the existing SQLite database. Existing rows migrate with an empty owner
ID and are not exposed to new accounts.

Configure these server-side environment values (in Railway's service
Variables, or in the ignored `.env` file locally) before enabling accounts:

- `SUPABASE_URL` — Supabase project HTTPS URL
- `SUPABASE_ANON_KEY` or `SUPABASE_PUBLISHABLE_KEY` — public project key used
  by the backend to call Supabase Auth; never use a service-role key
- `ALPHA_OWNER_EMAIL` — verified Supabase account email that receives the
  owner designation; Railway sets this to `smhmdamyn355@gmail.com`
- `SUPABASE_AUTH_REDIRECT_URL=alphaai://auth-callback` — optional Android
  verification and password-recovery deep link
- `GROQ_API_KEY` — stays on the Python server and is never sent to Android
- Email OTP is the primary web sign-in method. The app calls Supabase Auth `/otp` and `/verify`; configure the Supabase Magic Link email template to display `{{ .Token }}` so users receive a six-digit code. No Google OAuth or SMS provider is required.

Railway provides `PORT`; do not hard-code a different port. The web client is
served by the same Railway service as the API and uses same-origin requests.
Do not add wildcard CORS access or put Supabase keys in `ui_6.html`; the
browser stores its tab-scoped session in `sessionStorage`. The
Android client is native and does not depend on browser CORS.

In Supabase Auth, enable email/password sign-in and email confirmation. Add
`alphaai://auth-callback` to the project's allowed redirect URLs. Confirmation
and recovery links must redirect to that URI; the Android app handles
Supabase's `token_hash` link or access/refresh tokens returned in the URI
fragment. The runtime rate limit is per source IP and hashed email/token in
SQLite; keep an additional rate limit at the public reverse proxy, since
proxy deployments otherwise share one observed client address.

Private chat API calls now require `Authorization: Bearer <access_token>`.
`POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/recover`,
`/auth/resend-verification`, and `/auth/verify` are public authentication
operations; `/auth/me`, `/auth/profile`, `/auth/password`, `/auth/logout`, and
`/chat` require a valid, email-confirmed Supabase session. Tokens are encrypted
using Android Keystore-backed AES-GCM before storage on the device.

The web UI at `/` uses email OTP as its primary sign-in path through
`POST /auth/otp/send` and `POST /auth/otp/verify`. The legacy email/password
flow remains available as a secondary fallback. The UI restores and refreshes
sessions through `/auth/me` and `/auth/refresh`, and calls `/auth/logout`
before clearing local session tokens. Chat requests send the
access token to the existing protected `/chat` route; logged-out users see
only the sign-in form. The web client displays login progress and Persian
errors without exposing provider keys. Do not expose an unauthenticated chat
proxy or Supabase service-role secret publicly. Serve the API only over HTTPS.

## Email OTP sign-in

Email OTP is the primary web sign-in method. Supabase Auth sends a one-time
code using `/auth/otp`; users enter the six-digit value and the backend
verifies it with `/auth/verify` using type `email`. Configure the Supabase
Magic Link email template to include `{{ .Token }}` (the numeric OTP), and
keep email confirmation enabled. The Send Email Hook already includes the
provided token in the ALPHA email. Passkey remains a future enhancement.
Google OAuth is not used by the web sign-in flow.

## Android app

A native Android client is in [`android-app`](android-app/README.md). It calls
the `/chat` API over HTTPS and never contains the Groq key. The Python server
must be deployed behind HTTPS before configuring a release build. Do not expose
the current unauthenticated chat endpoint directly to the internet without
upstream rate limits, quotas, and monitoring; requests to the API can incur
provider charges. The regular `android-build.yml` workflow is test-only: it
builds and uploads a debug APK artifact (`alpha-ai-android-debug-ci`, retained
for 7 days). It does not build or label an AAB as a release.

For signed delivery, configure the five owner-managed GitHub Actions secrets
and manually run `.github/workflows/android-release.yml`. It checks the live
HTTPS backend, validates the existing owner keystore and key credentials,
runs Python and Android release tests, builds `app-release.apk` and
`app-release.aab`, verifies their signatures, and uploads
`alpha-ai-6.0-signed-android` for 30 days. With the `publish_internal` option
enabled and a configured Google Play service-account secret, the same run can
upload the signed AAB to internal testing. After testing, the owner promotes
that release to production manually in Play Console. Store listing and privacy
requirements must be completed by the owner. See
[`android-app/SIGNING.fa.md`](android-app/SIGNING.fa.md) for setup steps.


## Offline-first local neural core

By default, `ALPHA_MODE` is `offline`. In this mode, chat uses
`alpha_local_core.py`, a small feed-forward neural intent classifier written
from scratch with Python's standard library. Its weights are initialized
randomly and trained on the bundled examples; no pretrained model weights or
external inference API are used. If `alpha_core_weights.json` is missing,
the engine trains the bundled small model locally and saves the weights.

This is a bounded intent classifier, not a general-purpose large language
model. It can handle the included basic intents and explicitly reports when a
message is outside its training scope. To train manually:

```sh
python train_local_core.py --epochs 700
python -m unittest discover -s tests -p 'test_local_core.py'
```

Groq is optional and only used when `ALPHA_MODE=online` and
`GROQ_API_KEY` is configured. The default does not require Groq or internet
access for the local intent responses.
