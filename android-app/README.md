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

Set `API_BASE_URL` to the HTTPS origin serving `server.py`; do not include
`/chat` in the value. For example:

```sh
export API_BASE_URL="https://api.example.com"
gradle :app:installDebug
```

For Android Studio, open this directory as a Gradle project and set
`API_BASE_URL` in the Gradle run environment or pass it as a Gradle project
property. If the value is missing, the app explains that it cannot connect.
Plain HTTP endpoints are rejected; Android cleartext traffic is disabled.

## Signed release workflow

The [`android-release.yml`](../.github/workflows/android-release.yml) workflow
builds a signed APK and AAB only when every required GitHub Actions secret is
present and the public HTTPS backend reports healthy. It uses Android SDK 36,
JDK 17, and Gradle 8.13; runs the Python and Android unit-test tasks; verifies
both signatures and confirms both files use the same upload certificate; then
uploads the signed files as a 30-day GitHub Actions artifact.

The workflow requires these exact Actions secrets:

- `ALPHA_KEYSTORE_BASE64` — base64-encoded, owner-created persistent upload
  keystore
- `ALPHA_STORE_PASSWORD` — keystore password
- `ALPHA_KEY_PASSWORD` — upload-key password
- `ALPHA_KEY_ALIAS` — alias of the existing upload key
- `API_BASE_URL` — public HTTPS origin for the backend, without `/chat`

Create the upload keystore once on the owner's trusted computer and keep a
secure backup. Encode that same file locally (for example, `base64 -w 0
alpha-upload.jks` on Linux) and enter the result directly in **Repository
Settings → Secrets and variables → Actions**. Add the passwords, alias, and
HTTPS backend URL there as separate secrets. Never add their values, the
keystore, or a base64 copy of it to source, commits, workflow inputs, or issue
comments. The workflow checks secret presence and prints missing secret names
only; it never prints their values or the API URL.

Run **Actions → Signed Android release → Run workflow** to build and download
signed artifacts without publishing a GitHub Release. Push the `v6.0.0` tag
only after reviewing the release candidate; that successful build creates a
GitHub Release with the APK and AAB attached. The normal `android-build.yml`
workflow remains an unsigned PR/CI build and its artifact is not a store
release.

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

The chat endpoint has no user authentication and uses Groq on the server. Do
not expose it publicly without HTTPS, provider-spend limits, request rate
limits, monitoring, and an abuse-response plan at the hosting or reverse-proxy
layer. The bundled sample server is not a complete public-service security
boundary. The backend stores chat messages and notes in SQLite; Groq receives
the conversation history and saved-note context for model replies. Review and
publish `PRIVACY.md` with a real contact address and public URL before Play
submission.
