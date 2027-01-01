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

The default backend is the ALPHA production HTTPS service at
`https://alpha-ai-api-production.up.railway.app`. You can override it with
`API_BASE_URL` (without a path such as `/chat` or `/health`, query, or
fragment):

```sh
export API_BASE_URL="https://api.example.com"
gradle :app:installDebug
```

For Android Studio, set `API_BASE_URL` in the Gradle run environment or pass
it as a Gradle project property to use another HTTPS server. The local offline
mode remains available when the backend cannot be reached. Plain HTTP
endpoints are rejected; Android cleartext traffic is disabled.

## Offline Rust engine

The Android offline screen loads the Rust `alpha_core` library through JNI when it is packaged. CI builds the native library for `armeabi-v7a` and `arm64-v8a`, so the 32-bit ARM ABI used by some older Android phones is included. When native loading fails, the Java compatibility core is used instead and the status screen reports that state.

The Rust model is a small seven-intent classifier trained from random initialization on-device at first use. It has no pretrained weights, external AI API, or network requirement. It is not a general-purpose language model. Notes and chat history remain in the device's SQLite database. iOS and desktop integration are future work and are not claimed as completed here.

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
`alpha-ai-6.0.1-signed-android` for 30 days.

The workflow requires these four Actions secrets:

- `ALPHA_KEYSTORE_BASE64` — base64-encoded, owner-created persistent upload
  keystore
- `ALPHA_STORE_PASSWORD` — keystore password
- `ALPHA_KEY_PASSWORD` — upload-key password
- `ALPHA_KEY_ALIAS` — alias of the existing upload key

Use the existing owner upload keystore from previous releases; never generate
a replacement or change its passwords or alias. First inspect its actual type
and alias on the trusted owner computer with
`keytool -list -v -keystore /path/to/owner-upload-keystore` and confirm the
release alias is a `PrivateKeyEntry`. Encode that same file locally (for
example, `base64 -w 0 /path/to/owner-upload-keystore` on Linux) and enter the
result directly in [GitHub Actions repository
secrets](https://github.com/MohammadAmin00/alpha-ai/settings/secrets/actions/new).
The release workflow pins the verified production HTTPS backend origin; no backend URL secret is required.
Never add their values, the keystore, or a base64 copy of it to source,
commits, workflow inputs, or issue comments. The workflow prints missing
secret names only, never their values or the backend URL.

Run **Actions → Signed Android release → Run workflow** to validate the owner
keystore and build signed artifacts. Leave `publish_internal` disabled to build
only, or enable it to upload the validated AAB to Google Play internal testing.
Set `version_code` higher than every version already uploaded to Play. Only
after testers and the owner approve the internal release should the owner
promote that same release to production manually in Play Console.

For internal-track publishing, first create the app in Play Console with the
application ID below and upload the first signed AAB manually. Google Play
requires the app to exist before the upload API can target it. Configure
Google Play Android Developer API access and add the service account JSON as
the `PLAY_STORE_SERVICE_ACCOUNT_JSON` secret in the GitHub Actions environment
`google-play-internal`. Restrict that environment to the `main` branch and do
not commit or print the credential.

The workflow's default `version_code` is `2`, assuming the current version
code `1` was used for the required first manual upload. If Play already has a
higher version code, enter a still-higher value. Production is not uploaded by
the workflow; promote the tested internal release manually to avoid
re-uploading a version code that Play already accepted.

The app identity remains `com.mohammadamin.alphaai60`. Retain the same upload
keystore, alias, and passwords for every update. Google Play App Signing is
recommended: the owner's upload key signs each AAB, while Google manages the
app-signing key. The owner must approve production promotion in Play Console.

See [SIGNING.fa.md](SIGNING.fa.md) for the owner-focused Persian setup steps.

The Android application ID is `com.mohammadamin.alphaai60`; changing it after
the first Play upload creates a different app. Before submission, configure
the final API host, verify Google's current target API requirements, create a
store listing and screenshots, provide a public privacy-policy URL, complete
the data-safety questionnaire, and test the signed bundle. `PRIVACY.md` is a
draft with placeholders and must be completed and published before Play
submission. These owner-controlled Play Console steps cannot be completed by
the build workflow.

## Backend and privacy requirements

Chat requests require a verified Supabase session and the backend scopes
messages and notes to the authenticated user. Keep the service behind HTTPS
with provider-spend limits, request rate limits, monitoring, and an
abuse-response plan at the hosting or reverse-proxy layer. The bundled sample
server is not a complete public-service security boundary. The backend stores
chat messages and notes in SQLite; Groq receives the conversation history and
saved-note context for model replies. Review and publish `PRIVACY.md` with a
real contact address and public URL before Play submission.
