# ALPHA AI 6.0

# سند مرجع معماری نهایی

برای مشاهدهٔ طراحی یکپارچهٔ محصول، معماری هدف، اصول استقلال مدل، حافظه، آموزش معلم‌محور، امنیت، چندسکویی و مراحل اجرایی، به [سند طراحی نهایی ALPHA AI](docs/FINAL_PROJECT_DESIGN.fa.md) مراجعه کنید. این سند وضعیت فعلی را از قابلیت‌های هدف تفکیک می‌کند.


A Persian-first chat application with an offline-first symbolic core and
SQLite-backed conversation memory. The current ALPHA CORE foundation uses only
Python's standard library and does not call Groq, OpenAI, Gemini, or another
remote language-model API.

**Capability boundary:** the Python service core remains deterministic and rule-based. The native Android offline core now also includes a small five-intent neural classifier (greeting, thanks, identity, help, wellbeing), trained on-device from random initialization with 33 original examples and 450 SGD epochs. Its learned weights are stored locally in SQLite. This is a narrow intent classifier, not a general-purpose conversational language model; broad language generation still requires substantially more original licensed data, a larger model, held-out evaluation, and deployment work. No pretrained weights are used.

## Run

Requires Python 3.9 or newer. No third-party Python packages are needed.

```sh
python server.py
```

The app listens on `0.0.0.0:8765` by default. Set `PORT` to change the port.
The SQLite database (`alpha_memory.db`) is created beside the application.
`GET /health` provides a JSON health status. Offline commands include:

- `یادداشت <متن>` — save a note
- `حافظه` — show the 10 most recent notes
- `وضعیت` — show core, memory, and message-count status
- `کمک` — show available offline commands

Unknown topics receive an explicit limitation response instead of being sent
to a cloud model or silently failing. The current rule-based core has limited
coverage and must not be represented as a trained general-purpose AI.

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
  owner designation
- `SUPABASE_AUTH_REDIRECT_URL=alphaai://auth-callback` — optional Android
  verification and password-recovery deep link
- Email OTP is the primary web sign-in method. The app calls Supabase Auth
  `/otp` and `/verify`; configure the Supabase Magic Link email template to
  display `{{ .Token }}` so users receive a six-digit code.

Railway provides `PORT`; do not hard-code a different port. The web client is
served by the same Railway service as the API and uses same-origin requests.
Do not add wildcard CORS access or put Supabase keys in `ui_6.html`; the
browser stores its tab-scoped session in `sessionStorage`. The Android
client is native and does not depend on browser CORS.

In Supabase Auth, enable email/password sign-in and email confirmation. Add
`alphaai://auth-callback` to the project's allowed redirect URLs. Confirmation
and recovery links must redirect to that URI; the Android app handles
Supabase's `token_hash` link or access/refresh tokens returned in the URI
fragment. The runtime rate limit is per source IP and hashed email/token in
SQLite; keep an additional rate limit at the public reverse proxy, since
proxy deployments otherwise share one observed client address.

Private chat API calls require `Authorization: Bearer <access_token>`.
`POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/recover`,
`/auth/resend-verification`, and `/auth/verify` are public authentication
operations; `/auth/me`, `/auth/profile`, `/auth/password`, `/auth/logout`,
and `/chat` require a valid, email-confirmed Supabase session. Tokens are
encrypted using Android Keystore-backed AES-GCM before storage on the device.

The web UI at `/` uses email OTP as its primary sign-in path through
`POST /auth/otp/send` and `POST /auth/otp/verify`. The legacy email/password
flow remains available as a secondary fallback. The UI restores and refreshes
sessions through `/auth/me` and `/auth/refresh`, and calls `/auth/logout`
before clearing local session tokens. Chat requests send the access token to
the protected `/chat` route; logged-out users see only the sign-in form.
Serve the API only over HTTPS.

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
the `/chat` API over HTTPS. The backend core no longer requires a remote
language-model provider. The regular `android-build.yml` workflow is
test-only: it builds and uploads a debug APK artifact
(`alpha-ai-android-debug-ci`, retained for 7 days). It does not build or
label an AAB as a release.

For signed delivery, configure the four owner-managed GitHub Actions signing secrets
and manually run `.github/workflows/android-release.yml`. It checks the live
HTTPS backend, validates the existing owner keystore and key credentials,
runs Python and Android release tests, builds `app-release.apk` and
`app-release.aab`, verifies their signatures, and uploads
`alpha-ai-6.0.1-signed-android` for 30 days. With the `publish_internal` option
enabled and a configured Google Play service-account secret, the same run can
upload the signed AAB to internal testing. After testing, the owner promotes
that release to production manually in Play Console. Store listing and privacy
requirements must be completed by the owner. See
[`android-app/SIGNING.fa.md`](android-app/SIGNING.fa.md) for setup steps.


## Native Rust offline core (Android)

The `alpha-core` crate adds a small Rust inference engine to the Android offline mode. It is compiled as `libalpha_core.so` for `armeabi-v7a` (including Galaxy A11-class 32-bit ARM devices) and `arm64-v8a`, then loaded through the Android JNI bridge. The build workflows run Rust unit tests before packaging the native library into the APK/AAB. If the library is not present or cannot be loaded, the existing Java compatibility core remains available.

The model is trained locally from deterministic random initialization using the small intent examples in the source; it does not download pretrained weights or call a remote model. It uses word and character n-gram features to classify seven basic intents. **This is a compact intent classifier, not a general-purpose language model.** SQLite continues to store Android notes and conversation history. The Rust crate is the foundation for future platform bindings; iOS and desktop bindings are not implemented by this change.

## Optional internet search (no external AI)

The Python service can search the public web when the user explicitly sends
`جستجو: عبارت موردنظر` (or `/search عبارت`). Search is implemented with
Python's standard-library HTTP client and DuckDuckGo's public HTML results.
Only search titles, snippets, and source URLs are returned. The search module
does not send chat history or SQLite notes to the search provider, and it does
not call a remote language model. Normal conversation and local memory remain
on the local ALPHA core. If the network is unavailable, the search request
returns a clear error and local functions remain available.

Example: `جستجو: آخرین اخبار فناوری`

This web-search feature is available when the Python backend is deployed with
outbound HTTPS access. It does not imply that the on-device Android-only
offline screen has web search while disconnected from the backend.
