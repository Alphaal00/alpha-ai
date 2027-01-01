"""Validate and clean teacher-generated examples before ALPHA training.

No chat history, SQLite memory, or private account data is read here. Only the
explicit JSONL file supplied to the command is processed.
"""
import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path


ALLOWED_RIGHTS_BASES = {
    "owner-authored", "public-domain", "licensed", "provider-terms-permit",
}
EMAIL_PATTERN = re.compile(
    r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"
)
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)


def normalize_text(value):
    value = unicodedata.normalize("NFC", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    return value.strip()


def contains_sensitive_pattern(text):
    if EMAIL_PATTERN.search(text):
        return True
    return any(pattern.search(text) for pattern in SECRET_PATTERNS)


def validate_record(record, min_response_chars=12):
    if not isinstance(record, dict):
        raise ValueError("record must be a JSON object")
    required = ("prompt", "response", "teacher", "model", "rights_basis", "license")
    for key in required:
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError("missing or empty required field: " + key)

    prompt = normalize_text(record["prompt"])
    response = normalize_text(record["response"])
    if len(prompt) < 3 or len(prompt) > 20000:
        raise ValueError("prompt length is outside the permitted range")
    if len(response) < min_response_chars or len(response) > 50000:
        raise ValueError("response length is outside the permitted range")
    if record["rights_basis"] not in ALLOWED_RIGHTS_BASES:
        raise ValueError("rights_basis is not an approved value")
    if len(record["license"].strip()) > 1000:
        raise ValueError("license reference is too long")
    if contains_sensitive_pattern(prompt) or contains_sensitive_pattern(response):
        raise ValueError("possible email address or credential detected")

    return {
        "prompt": prompt,
        "response": response,
        "teacher": record["teacher"].strip()[:200],
        "model": record["model"].strip()[:200],
        "rights_basis": record["rights_basis"],
        "license": record["license"].strip(),
        "source_kind": str(record.get("source_kind", "unspecified"))[:100],
    }


def clean_records(numbered_records, min_response_chars=12):
    accepted = []
    rejected = []
    seen = set()
    for line_number, record in numbered_records:
        try:
            cleaned = validate_record(record, min_response_chars)
            fingerprint = hashlib.sha256(
                (cleaned["prompt"] + "\0" + cleaned["response"]).encode("utf-8")
            ).hexdigest()
            if fingerprint in seen:
                raise ValueError("duplicate prompt-response pair")
            seen.add(fingerprint)
            accepted.append(cleaned)
        except (ValueError, TypeError) as exc:
            rejected.append({"line": line_number, "reason": str(exc)})
    return accepted, rejected


def prepare_dataset(input_path, output_path, rejects_path, min_response_chars=12):
    numbered_records = []
    with Path(input_path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                numbered_records.append((line_number, None))
                continue
            numbered_records.append((line_number, record))

    accepted, rejected = clean_records(numbered_records, min_response_chars)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for record in accepted:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    if rejects_path:
        rejects = Path(rejects_path)
        rejects.parent.mkdir(parents=True, exist_ok=True)
        with rejects.open("w", encoding="utf-8") as handle:
            for record in rejected:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {
        "accepted": len(accepted),
        "rejected": len(rejected),
        "output": str(output),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Filter teacher examples into a clean ALPHA JSONL dataset"
    )
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--rejects", default="reports/distillation-rejects.jsonl")
    parser.add_argument("--min-response-chars", type=int, default=12)
    args = parser.parse_args()
    if args.min_response_chars < 1:
        parser.error("min-response-chars must be positive")
    print(json.dumps(
        prepare_dataset(
            args.input, args.output, args.rejects, args.min_response_chars
        ),
        ensure_ascii=False,
    ))


if __name__ == "__main__":
    main()
