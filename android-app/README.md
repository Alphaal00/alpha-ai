# ALPHA AI 6.0 for Android

This is a native Android client for the ALPHA AI Python service. It uses
Android's built-in UI and networking APIs; it has no third-party runtime
libraries. The Groq API key stays on the backend and must never be added to the
Android project.

## Requirements

- JDK 17
- Gradle 8.13
- Android SDK Platform 36 and Build Tools 36.0.0
- An HTTPS deployment of this project's Python server

## Configure and run

Set `API_BASE_URL` to the HTTPS origin serving `server.py`; do not include a
path such as `/chat` or `/health`, a query, or a fragment. For example:

```sh
export API_BASE_URL="https://api.example.com"
./gradlew :app:installDebug
```

For Android Studio, open this directory as a Gradle project and set
`API_BASE_URL` in the Gradle run environment or pass it as a Gradle project
property. If the value is missing, the app explains that it cannot connect.
Plain HTTP endpoints are rejected; Android cleartext traffic is disabled.

## Test-only CI output

The regular `android-build.yml` workflow runs Python tests and Android debug
and release unit tests, builds only `app-debug.apk`, and uploads it as
`alpha-ai-android-debug-ci` for 7 days. This debug APK is for testing only;
that workflow does not create a release AAB or a Play-ready package.

## Signed release workflow

The [`android-release.yml`](../.github/workflows/android-release.yml) workflow
builds `app-release.apk` and `app-release.aab` only when every required GitHub
Actions secret is present and the public HTTPS backend health check passes. It
uses Android SDK 36, JDK 17, and Gradle 8.13; runs Python tests and Android
release unit tests; detects whether the restored owner keystore is JKS or
PKCS12, validates its passwords and private-key alias with `keytool`, and
verifies both signatures and their matching SHA-256 certificate. It checks the
AAB archive and required bundle entries before uploading
`alpha-ai-6.0-signed-android` for 30 days.

The workflow requires these exact Actions secrets:

- `ALPHA_KEYSTORE_BASE64` — base64-encoded, owner-created persistent upload
  keystore
- `ALPHA_STORE_PASSWORD` — keystore password
- `ALPHA_KEY_PASSWORD` — upload-key password
- `ALPHA_KEY_ALIAS` — alias of the existing upload key
- `API_BASE_URL` — public HTTPS origin for the backend, without a path

Use the existing owner upload keystore from previous releases; never generate
a replacement or change its passwords or alias. First inspect its actual type
and alias on the trusted owner computer with
`keytool -list -v -keystore /path/to/owner-upload-keystore` and confirm the
release alias is a `PrivateKeyEntry`. Encode that same file locally (for
example, `base64 -w 0 /path/to/owner-upload-keystore` on Linux) and enter the
result directly in [GitHub Actions repository
secrets](https://github.com/MohammadAmin00/alpha-ai/settings/secrets/actions/new).
Add the passwords, alias, and HTTPS backend origin there as separate secrets.
Never add their values, the keystore, or a base64 copy of it to source,
commits, workflow inputs, or issue comments. The workflow prints missing
secret names only, never their values or the backend URL.

Run **Actions → Signed Android release → Run workflow** to validate the owner
keystore, build and download signed artifacts without publishing a GitHub
Release. Review the workflow report, certificate fingerprint, and both
artifacts before approving release. Only then may the owner push the
`v6.0.0` tag; its successful signed build creates a GitHub Release with the
APK and AAB attached. Google Play publishing remains a separate owner-approved
step.

The app identity remains `com.mohammadamin.alphaai60`. Retain the same upload
keystore, alias, and passwords for every update. Google Play App Signing is
recommended: the owner's upload key signs each AAB, while Google manages the
app-signing key. Google Play submission is not automated here and requires the
owner's Play Console access and explicit approval.

See [SIGNING.fa.md](SIGNING.fa.md) for the owner-focused Persian setup steps.

The Android application ID is `com.mohammadamin.alphaai60`; changing it after
the first Play upload creates a different app. Before submission, configure
the final API host, verify Google's current target API requirements, create a
store listing and screenshots, provide a public privacy-policy URL, complete
the data-safety questionnaire, test the signed bundle, and use the owner’s
Google Play Console account. Play publication requires those owner-controlled
steps and is not performed by the build workflow.

## Backend and privacy requirements

Chat requests require a verified Supabase session and the backend scopes
messages and notes to the authenticated user. Keep the service behind HTTPS
with provider-spend limits, request rate limits, monitoring, and an
abuse-response plan at the hosting or reverse-proxy layer. The bundled sample
server is not a complete public-service security boundary. The backend stores
chat messages and notes in SQLite; Groq receives the conversation history and
saved-note context for model replies. Review and publish `PRIVACY.md` with a
real contact address and public URL before Play submission.
