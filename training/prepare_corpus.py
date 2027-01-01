#!/usr/bin/env python3
"""Build a deduplicated training corpus from explicitly licensed local text files.

This tool does not download or scrape data. Every input must be declared in a
manifest with a reviewable license, source URL, attribution and SHA-256 hash.
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

# Conservative allowlist. Check the exact license terms and jurisdiction before use.
ALLOWED_LICENSES = {
    "CC0-1.0",
    "CC-BY-4.0",
    "CC-BY-3.0",
    "PUBLIC-DOMAIN",
}
BLOCKED_MARKERS = ("NC", "ND", "NONCOMMERCIAL", "NO-DERIVATIVES", "UNKNOWN", "ALL-RIGHTS-RESERVED")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize(text):
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\t\f\v ]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, help="JSON manifest describing local source files")
    parser.add_argument("--out", default="corpus/alpha_corpus.txt")
    args = parser.parse_args()

    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("sources")
    if not isinstance(entries, list) or not entries:
        raise SystemExit("Manifest must contain a non-empty 'sources' array.")

    base = manifest_path.parent
    seen_hashes = set()
    chunks = []
    audit = []
    for index, item in enumerate(entries, start=1):
        required = ("path", "source_url", "license", "attribution", "sha256")
        missing = [key for key in required if not item.get(key)]
        if missing:
            raise SystemExit(f"Source #{index}: missing {', '.join(missing)}")
        license_id = str(item["license"]).upper()
        if license_id in {"CC-BY-4.0", "CC-BY-3.0", "CC0-1.0", "PUBLIC-DOMAIN"}:
            pass
        elif any(marker in license_id for marker in BLOCKED_MARKERS):
            raise SystemExit(f"Source #{index}: license is not allowed: {item['license']}")
        else:
            raise SystemExit(f"Source #{index}: license requires manual legal review: {item['license']}")

        path = (base / item["path"]).resolve()
        if not path.is_file():
            raise SystemExit(f"Source #{index}: file not found: {path}")
        actual_hash = sha256(path)
        if actual_hash.lower() != str(item["sha256"]).lower():
            raise SystemExit(f"Source #{index}: SHA-256 mismatch for {item['path']}")
        if actual_hash in seen_hashes:
            audit.append({"path": item["path"], "status": "duplicate-skipped"})
            continue
        seen_hashes.add(actual_hash)
        content = normalize(path.read_text(encoding="utf-8"))
        if len(content) < 100:
            raise SystemExit(f"Source #{index}: suspiciously short text file: {item['path']}")
        chunks.append(content)
        audit.append({
            "path": item["path"],
            "source_url": item["source_url"],
            "license": item["license"],
            "attribution": item["attribution"],
            "sha256": actual_hash,
            "status": "included",
            "characters": len(content),
        })

    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(chunks) + "\n", encoding="utf-8")
    audit_path = output.with_suffix(output.suffix + ".audit.json")
    audit_path.write_text(json.dumps({
        "output": str(output),
        "sources": audit,
        "unique_sources": len(seen_hashes),
        "characters": sum(map(len, chunks)),
        "note": "This report records supplied metadata; it is not legal advice or independent proof of rights."
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Prepared {len(seen_hashes)} sources, {sum(map(len, chunks))} characters.")
    print(f"Corpus: {output}")
    print(f"Audit: {audit_path}")


if __name__ == "__main__":
    main()
