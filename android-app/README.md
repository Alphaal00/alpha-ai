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

## Build a Play bundle

Configure the service and build an unsigned bundle for local testing:

```sh
export API_BASE_URL="https://your-real-api-host.example"
gradle :app:bundleRelease
```

The output is `app/build/outputs/bundle/release/app-release.aab`. An unsigned
bundle cannot be uploaded to Google Play.

Create and safeguard a private upload keystore outside the repository. Supply
its path and passwords only in your local shell or a protected signing system:

```sh
export ALPHA_STORE_FILE="/secure/path/alpha-upload.jks"
export ALPHA_STORE_PASSWORD="..."
export ALPHA_KEY_ALIAS="alpha-upload"
export ALPHA_KEY_PASSWORD="..."
gradle :app:bundleRelease
```

Back up the keystore and passwords securely. Never commit them or place them
in the Android package, source, or public CI logs. The GitHub Actions workflow
only verifies compilation and produces an unsigned CI artifact.
See [SIGNING.fa.md](SIGNING.fa.md) for the Persian step-by-step signing guide.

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
