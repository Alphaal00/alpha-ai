"""Release preflight checks that never print secret values or backend URLs."""

import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

REQUIRED_SECRETS = (
    "ALPHA_KEYSTORE_BASE64",
    "ALPHA_STORE_PASSWORD",
    "ALPHA_KEY_PASSWORD",
    "ALPHA_KEY_ALIAS",
)


class PreflightError(ValueError):
    pass


class HTTPSOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        if urllib.parse.urlsplit(new_url).scheme.lower() != "https":
            raise PreflightError("The HTTPS backend redirected to an insecure URL.")
        return super().redirect_request(
            request, file_pointer, code, message, headers, new_url
        )


def missing_secrets(environment):
    return [name for name in REQUIRED_SECRETS if not environment.get(name, "").strip()]


def validate_api_base_url(value):
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise PreflightError("API_BASE_URL is missing or invalid.")
    parsed = urllib.parse.urlsplit(value.strip())
    try:
        parsed.port
    except ValueError as error:
        raise PreflightError("API_BASE_URL must be a valid public HTTPS URL.") from error
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise PreflightError(
            "API_BASE_URL must be a public HTTPS server origin without credentials, path, query, or fragment."
        )
    return value.strip().rstrip("/")


def verify_health_payload(status, body):
    if status != 200:
        raise PreflightError("The HTTPS backend health check did not return HTTP 200.")
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PreflightError("The HTTPS backend returned an invalid health response.") from error
    if not isinstance(payload, dict) or payload.get("engine") != "ALPHA AI 6.0" or payload.get("status") != "online":
        raise PreflightError("The HTTPS backend is not reporting ALPHA AI 6.0 online.")


def check_backend(value, opener=urllib.request.urlopen, sleep=time.sleep):
    base_url = validate_api_base_url(value)
    request = urllib.request.Request(
        base_url + "/health",
        headers={"Accept": "application/json"},
        method="GET",
    )
    if opener is urllib.request.urlopen:
        opener = urllib.request.build_opener(HTTPSOnlyRedirectHandler()).open

    for attempt in range(4):
        try:
            with opener(request, timeout=20) as response:
                body = response.read(64 * 1024 + 1)
                if len(body) > 64 * 1024:
                    raise PreflightError("The HTTPS backend health response is too large.")
                verify_health_payload(response.status, body)
                return
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 3:
                raise PreflightError(
                    f"The HTTPS backend returned HTTP {error.code} during the health check."
                ) from error
            retry_after = error.headers.get("Retry-After", "")
            try:
                delay = min(max(int(retry_after), 1), 60)
            except (TypeError, ValueError):
                delay = 5 * (2 ** attempt)
            sleep(delay)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise PreflightError("The HTTPS backend could not be reached.") from error


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-secrets", action="store_true")
    mode.add_argument("--check-backend", action="store_true")
    args = parser.parse_args()

    if args.check_secrets:
        missing = missing_secrets(os.environ)
        if missing:
            print("Missing required GitHub Secrets: " + ", ".join(missing))
            return 1
        print("All required release secret names are configured.")
        return 0

    try:
        check_backend(os.environ.get("API_BASE_URL", ""))
    except PreflightError as error:
        print(str(error))
        return 1
    print("Public HTTPS backend health check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
