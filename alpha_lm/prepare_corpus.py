#!/usr/bin/env python3
"""Prepare source-separated ALPHA-LM corpora from locally supplied licensed text.

No network access or scraping occurs. Every input is pinned by SHA-256 and
assigned as a whole source/document to exactly one split.
"""
import argparse
from datetime import date
import hashlib
import json
import re
import unicodedata
from pathlib import Path

ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "PUBLIC-DOMAIN"}
SPLITS = ("train", "validation", "test")
LANGUAGE_TAG = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")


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


def prepare(manifest_path, output_dir):
    manifest_path = Path(manifest_path).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("sources")
    if not isinstance(entries, list) or len(entries) < 3:
        raise ValueError("manifest must contain at least three source entries")
    grouped = {split: [] for split in SPLITS}
    seen_hashes = set()
    audit_sources = []

    for index, item in enumerate(entries, start=1):
        required = (
            "path", "source_url", "source_version", "language", "license",
            "attribution", "sha256", "split", "rights_review_status",
            "rights_evidence_url", "model_training_permission",
            "commercial_use_permission", "corpus_redistribution_permission",
            "weight_distribution_review_status", "privacy_review_status",
            "reviewer", "reviewed_at",
        )
        missing = [key for key in required if not item.get(key)]
        if missing:
            raise ValueError(f"source #{index}: missing {', '.join(missing)}")
        language = str(item["language"])
        if not LANGUAGE_TAG.fullmatch(language):
            raise ValueError(f"source #{index}: invalid language tag: {language}")
        split = item["split"]
        if split not in SPLITS:
            raise ValueError(f"source #{index}: split must be one of {SPLITS}")
        if item["rights_review_status"] != "approved":
            raise ValueError(f"source #{index}: rights review is not approved")
        if item["model_training_permission"] != "allowed":
            raise ValueError(f"source #{index}: model-training permission is not approved")
        if item["commercial_use_permission"] != "allowed":
            raise ValueError(f"source #{index}: commercial-use permission is not approved")
        if item["corpus_redistribution_permission"] != "allowed":
            raise ValueError(f"source #{index}: corpus redistribution permission is not approved")
        if item["weight_distribution_review_status"] != "approved":
            raise ValueError(f"source #{index}: model-weight distribution review is not approved")
        if item["privacy_review_status"] != "passed":
            raise ValueError(f"source #{index}: privacy review has not passed")
        source_version = str(item["source_version"])
        if "REPLACE" in source_version.upper() or "PENDING" in source_version.upper():
            raise ValueError(f"source #{index}: source_version is still a placeholder")
        source_url = str(item["source_url"])
        if not source_url.startswith("https://"):
            raise ValueError(f"source #{index}: source URL must use HTTPS")
        evidence_url = str(item["rights_evidence_url"])
        if not evidence_url.startswith("https://"):
            raise ValueError(f"source #{index}: rights evidence URL must use HTTPS")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", str(item["sha256"])):
            raise ValueError(f"source #{index}: SHA-256 must contain exactly 64 hexadecimal characters")
        if "PLACEHOLDER" in str(item["attribution"]).upper():
            raise ValueError(f"source #{index}: attribution is still a placeholder")
        if "PENDING" in str(item["reviewer"]).upper():
            raise ValueError(f"source #{index}: reviewer is still pending")
        try:
            date.fromisoformat(str(item["reviewed_at"]))
        except ValueError as exc:
            raise ValueError(f"source #{index}: reviewed_at must be an ISO date") from exc
        license_id = str(item["license"]).upper()
        if license_id not in ALLOWED_LICENSES:
            raise ValueError(f"source #{index}: license is not allowlisted: {item['license']}")
        path = (manifest_path.parent / item["path"]).resolve()
        if not path.is_relative_to(manifest_path.parent):
            raise ValueError(f"source #{index}: path escapes the manifest directory")
        if not path.is_file():
            raise ValueError(f"source #{index}: file not found: {item['path']}")
        actual_hash = sha256(path)
        if actual_hash.lower() != str(item["sha256"]).lower():
            raise ValueError(f"source #{index}: SHA-256 mismatch: {item['path']}")
        if actual_hash in seen_hashes:
            raise ValueError(f"source #{index}: duplicate content hash across sources/splits")
        seen_hashes.add(actual_hash)
        text = normalize(path.read_text(encoding="utf-8"))
        if len(text) < 100:
            raise ValueError(f"source #{index}: text is too short: {item['path']}")
        grouped[split].append(text)
        audit_sources.append({
            "path": item["path"], "source_url": source_url,
            "source_version": source_version,
            "language": language,
            "license": item["license"], "attribution": item["attribution"],
            "rights_review_status": item["rights_review_status"],
            "rights_evidence_url": evidence_url,
            "model_training_permission": item["model_training_permission"],
            "commercial_use_permission": item["commercial_use_permission"],
            "corpus_redistribution_permission": item["corpus_redistribution_permission"],
            "weight_distribution_review_status": item["weight_distribution_review_status"],
            "privacy_review_status": item["privacy_review_status"],
            "reviewer": item["reviewer"], "reviewed_at": item["reviewed_at"],
            "sha256": actual_hash, "split": split, "characters": len(text),
        })

    missing_splits = [split for split in SPLITS if not grouped[split]]
    if missing_splits:
        raise ValueError(f"each split needs at least one source: missing {missing_splits}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for split in SPLITS:
        target = output_dir / f"{split}.txt"
        target.write_text("\n\n".join(grouped[split]) + "\n", encoding="utf-8")
        outputs[split] = {
            "path": target.name, "sha256": sha256(target),
            "sources": len(grouped[split]),
            "characters": sum(map(len, grouped[split])),
        }
    report = {
        "format": "alpha-corpus-audit-v1",
        "source_manifest_sha256": sha256(manifest_path),
        "outputs": outputs,
        "sources": audit_sources,
        "split_policy": "whole source files; no source is shared across splits",
        "legal_note": "Metadata and allowlist checks are not independent legal verification.",
    }
    report_path = output_dir / "corpus-audit.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description="Prepare licensed ALPHA-LM train/validation/test corpora")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output-dir", default="data/alpha-corpus")
    args = parser.parse_args()
    report = prepare(args.manifest, args.output_dir)
    print(json.dumps({"outputs": report["outputs"], "audit": str(Path(args.output_dir) / "corpus-audit.json")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
