"""Generate candidate ALPHA training examples with an optional teacher model.

This module is an offline preparation tool, not part of ALPHA inference. It
supports OpenAI-compatible chat-completions endpoints, including local servers.
Only prompts from the explicitly supplied JSONL file are sent to the endpoint.
"""
import argparse
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


DEFAULT_SYSTEM_PROMPT = (
    "You are a careful language-model teacher. Answer the user's prompt "
    "accurately, clearly, and self-containedly. Use the same language as the "
    "prompt. Do not invent citations, credentials, or personal experiences."
)


def request_chat_completion(
    base_url, model, system_prompt, user_prompt, api_key=None,
    timeout=90, temperature=0.2, max_tokens=2048,
):
    """Call one OpenAI-compatible chat-completions endpoint."""
    if not base_url or not model:
        raise ValueError("base_url and model are required")
    parsed = urlparse(base_url)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise ValueError("base_url must be an http(s) URL")
    if parsed.scheme == "http" and parsed.hostname not in (
        "localhost", "127.0.0.1", "::1"
    ):
        raise ValueError("non-local teacher endpoints must use HTTPS")

    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": float(temperature),
        "max_tokens": int(max_tokens),
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    request = Request(
        url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers, method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(
            "teacher endpoint returned HTTP {}: {}".format(exc.code, detail)
        ) from exc
    except URLError as exc:
        raise RuntimeError("could not reach teacher endpoint: {}".format(exc)) from exc

    try:
        content = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("teacher endpoint returned an unexpected response") from exc
    if not isinstance(content, str) or not content.strip():
        raise ValueError("teacher returned an empty or non-text response")
    return content.strip()


def read_prompt_file(path):
    """Read JSONL rows containing a prompt string and optional topic/id."""
    rows = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    "invalid JSON on prompt line {}".format(line_number)
                ) from exc
            if not isinstance(row, dict) or not isinstance(row.get("prompt"), str):
                raise ValueError(
                    "prompt line {} must contain a prompt string".format(line_number)
                )
            prompt = row["prompt"].strip()
            if not prompt or len(prompt) > 20000:
                raise ValueError(
                    "prompt line {} is empty or exceeds 20,000 characters".format(
                        line_number
                    )
                )
            rows.append({
                "prompt": prompt,
                "prompt_id": str(row.get("id", line_number)),
            })
    if not rows:
        raise ValueError("prompt file contains no usable prompts")
    return rows


def generate_dataset(args):
    prompts = read_prompt_file(args.prompts)
    api_key = os.environ.get(args.api_key_env)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    generated = 0

    with output.open("a", encoding="utf-8") as handle:
        for row in prompts[:args.max_prompts or None]:
            answer = request_chat_completion(
                args.base_url, args.model, args.system_prompt, row["prompt"],
                api_key=api_key, timeout=args.timeout,
                temperature=args.temperature, max_tokens=args.max_tokens,
            )
            record = {
                "prompt": row["prompt"],
                "response": answer,
                "teacher": args.teacher_name,
                "model": args.model,
                "rights_basis": args.rights_basis,
                "license": args.license,
                "source_kind": "teacher-generated",
                "prompt_id": row["prompt_id"],
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            generated += 1
            print("generated={}/{}".format(generated, len(prompts)))
    return generated


def main():
    parser = argparse.ArgumentParser(
        description="Generate ALPHA teacher examples from an explicit prompt file"
    )
    parser.add_argument("--prompts", required=True, help="UTF-8 JSONL prompt file")
    parser.add_argument("--output", required=True, help="Append-only raw JSONL output")
    parser.add_argument(
        "--base-url", default=os.environ.get("ALPHA_TEACHER_BASE_URL"),
        help="OpenAI-compatible endpoint base URL",
    )
    parser.add_argument("--model", default=os.environ.get("ALPHA_TEACHER_MODEL"))
    parser.add_argument("--teacher-name", default="external-teacher")
    parser.add_argument("--api-key-env", default="ALPHA_TEACHER_API_KEY")
    parser.add_argument(
        "--rights-basis", required=True,
        choices=(
            "owner-authored", "public-domain", "licensed",
            "provider-terms-permit",
        ),
        help="Only select a basis that has actually been verified",
    )
    parser.add_argument(
        "--license", required=True,
        help="License or permission reference; never use an unverified claim",
    )
    parser.add_argument("--system-prompt", default=DEFAULT_SYSTEM_PROMPT)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--max-prompts", type=int, default=0)
    args = parser.parse_args()
    if not args.base_url or not args.model:
        parser.error("--base-url and --model (or their environment variables) are required")
    if not args.license.strip():
        parser.error("--license must describe the verified permission basis")
    if args.max_tokens < 1 or args.timeout < 1 or args.max_prompts < 0:
        parser.error("max-tokens and timeout must be positive; max-prompts cannot be negative")
    if not 0.0 <= args.temperature <= 2.0:
        parser.error("temperature must be between 0 and 2")
    generate_dataset(args)


if __name__ == "__main__":
    main()
