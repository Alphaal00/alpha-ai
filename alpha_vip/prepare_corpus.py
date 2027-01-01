"""Prepare an auditable, privacy-filtered JSONL corpus from approved sources only."""
import argparse
import hashlib
import json
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path

EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\w)(?:\+|00)?(?:[\d۰-۹٠-٩][\s().-]*){8,15}(?!\w)")
CHAR_TRANSLATION = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ۀ": "هٔ"})
LANGUAGE_TAG = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_text(value):
    text = unicodedata.normalize("NFC", value.translate(CHAR_TRANSLATION)).replace("\ufeff", "")
    text = re.sub(r"[\t\r\n\f\v ]+", " ", text)
    text = re.sub(r"\s*\u200c\s*", "\u200c", text)
    return text.strip()


def approved_sources(manifest_path):
    """Accept only sources with complete provenance, rights, privacy, and review evidence."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    datasets = manifest.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        raise ValueError("manifest has no approved datasets; training data is not authorized")

    required_strings = (
        "id", "url", "license", "license_url", "rights_holder", "version",
        "snapshot_sha256", "acquired_at", "reviewer", "reviewed_at",
    )
    approved = {}
    for item in datasets:
        if not isinstance(item, dict) or item.get("approval_status") != "approved":
            continue
        missing = [
            key for key in required_strings
            if not isinstance(item.get(key), str) or not item[key].strip()
        ]
        if missing:
            raise ValueError(
                f"approved source {item.get('id', '<unknown>')!r} is missing required evidence: "
                + ", ".join(missing)
            )
        if not re.fullmatch(r"[0-9a-f]{64}", item["snapshot_sha256"]):
            raise ValueError(f"source {item['id']!r} has an invalid snapshot_sha256")
        for field in ("training_use", "commercial_use"):
            if item.get(field) != "allowed":
                raise ValueError(f"source {item['id']!r} is not cleared for {field}")
        for field in ("privacy_review", "provenance_review"):
            if item.get(field) != "passed":
                raise ValueError(f"source {item['id']!r} has not passed {field}")
        if item["id"] in approved:
            raise ValueError(f"duplicate dataset id in manifest: {item['id']!r}")
        approved[item["id"]] = item

    if not approved:
        raise ValueError(
            "no dataset has complete approval evidence for provenance, license, "
            "commercial training, and privacy"
        )
    return approved


def prepare(input_path, manifest_path, output_path, seed=7101, evaluation_only=False):
    approved = approved_sources(manifest_path)
    records = []
    seen_hashes = set()
    seen_groups = set()
    rejected = Counter()

    with Path(input_path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {line_no}: invalid JSON") from exc
            if not isinstance(item, dict):
                raise ValueError(f"line {line_no}: expected a JSON object")
            source_id = item.get("source_id")
            if not isinstance(source_id, str) or source_id not in approved:
                raise ValueError(f"line {line_no}: source_id is not approved in the data manifest")
            source_meta = approved[source_id]
            language = item.get("language")
            if evaluation_only:
                if not isinstance(language, str) or not LANGUAGE_TAG.fullmatch(language):
                    raise ValueError(f"line {line_no}: evaluation records require a valid BCP-47 language tag")
                source_languages = source_meta.get("languages")
                if not isinstance(source_languages, list) or language not in source_languages:
                    raise ValueError(f"line {line_no}: language is not declared for approved source {source_id!r}")
            document_id = item.get("document_id")
            text = item.get("text")
            if not isinstance(document_id, str) or not document_id.strip():
                raise ValueError(f"line {line_no}: non-empty document_id is required")
            if not isinstance(text, str) or not text.strip():
                rejected["empty"] += 1
                continue

            attribution = None
            if source_meta.get("attribution_required", False):
                record_id = item.get("source_record_id") or item.get("record_id")
                author = item.get("author")
                source_url = item.get("source_url")
                record_license = item.get("license")
                allowed_licenses = source_meta.get("allowed_record_licenses", [source_meta["license"]])
                required_values = (record_id, author, source_url, record_license)
                if not all(isinstance(value, str) and value.strip() for value in required_values):
                    raise ValueError(
                        f"line {line_no}: attribution metadata is required for this source"
                    )
                if record_license not in allowed_licenses:
                    raise ValueError(
                        f"line {line_no}: record license is not allowed by the source manifest"
                    )
                attribution = {
                    "source_record_id": record_id,
                    "author": author,
                    "source_url": source_url,
                    "license": record_license,
                }

            normalized = normalize_text(text)
            if not normalized:
                rejected["empty"] += 1
                continue
            if EMAIL_RE.search(normalized):
                rejected["email"] += 1
                continue
            if URL_RE.search(normalized):
                rejected["url"] += 1
                continue
            if PHONE_RE.search(normalized):
                rejected["phone_or_long_number"] += 1
                continue

            text_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
            if text_hash in seen_hashes:
                rejected["exact_duplicate"] += 1
                continue
            seen_hashes.add(text_hash)

            group_key = f"{source_id}\0{document_id}"
            safe_document_id = hashlib.sha256(group_key.encode("utf-8")).hexdigest()
            seen_groups.add(safe_document_id)
            record = {
                "source_id": source_id,
                "language": language if isinstance(language, str) and LANGUAGE_TAG.fullmatch(language) else "und",
                "document_id": safe_document_id,
                "text": normalized,
                "text_sha256": text_hash,
            }
            if attribution is not None:
                record["attribution"] = attribution
            records.append(record)

    if len(seen_groups) < 3:
        raise ValueError(
            "at least three distinct approved documents are required for train/validation/test splits"
        )

    groups = sorted(seen_groups)
    random.Random(seed).shuffle(groups)
    if evaluation_only:
        test_count = len(groups)
        validation_count = 0
    else:
        test_count = max(1, round(len(groups) * 0.02))
        validation_count = max(1, round(len(groups) * 0.02))
        if test_count + validation_count >= len(groups):
            test_count = validation_count = 1

    test_groups = set(groups[:test_count])
    validation_groups = set(groups[test_count : test_count + validation_count])
    split_by_group = {
        group: (
            "test"
            if evaluation_only or group in test_groups
            else "validation"
            if group in validation_groups
            else "train"
        )
        for group in groups
    }

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    split_records = Counter()
    for record in records:
        split = split_by_group[record["document_id"]]
        record["split"] = split
        split_records[split] += 1

    with output.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    used_sources = sorted({record["source_id"] for record in records})
    source_registry = {
        source_id: {
            key: approved[source_id].get(key)
            for key in (
                "url",
                "license",
                "version",
                "approval_status",
                "attribution_required",
                "allowed_record_licenses",
                "license_url",
                "rights_holder",
                "snapshot_sha256",
                "acquired_at",
                "training_use",
                "commercial_use",
                "privacy_review",
                "provenance_review",
                "reviewer",
                "reviewed_at",
                "languages",
            )
            if key in approved[source_id]
        }
        for source_id in used_sources
    }
    report = {
        "schema_version": 1,
        "status": "prepared_for_evaluation" if evaluation_only else "prepared_not_trained",
        "raw_input_sha256": sha256_file(input_path),
        "prepared_output_sha256": sha256_file(output),
        "source_ids": used_sources,
        "source_registry": source_registry,
        "records_written": len(records),
        "documents_written": len(seen_groups),
        "record_counts_by_split": dict(split_records),
        "document_counts_by_split": {
            "train": len(groups) - test_count - validation_count,
            "validation": validation_count,
            "test": test_count,
        },
        "rejected_records": dict(rejected),
        "privacy_filter": {
            "action": "drop_entire_record_on_match",
            "patterns": ["email", "URL", "phone_or_long_number"],
            "limitation": "conservative pattern checks do not guarantee removal of all personal or sensitive data",
        },
        "seed": seed,
    }
    report_path = output.with_suffix(output.suffix + ".report.json")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--seed", type=int, default=7101)
    parser.add_argument("--evaluation-only", action="store_true", help="prepare an audited held-out evaluation set; every record must declare language")
    args = parser.parse_args()
    print(json.dumps(prepare(args.input, args.manifest, args.output, args.seed, args.evaluation_only), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
