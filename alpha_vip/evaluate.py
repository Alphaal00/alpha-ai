"""Independent multilingual language-model evaluation for ALPHA checkpoints.

Scores held-out next-token cross-entropy/perplexity by BCP-47 language tag.
This is a measurement harness, not a claim of language proficiency.
"""
import argparse
import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import torch

from .prepare_corpus import approved_sources
from .model import AlphaLanguageModel, ModelConfig
from .tokenizer import AlphaBPETokenizer


LANGUAGE_TAG = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_evaluation_audit(data_path, manifest_path, report_path=None):
    """Require a hash-matched evaluation report and currently approved source evidence."""
    data_path = Path(data_path)
    report_path = Path(report_path) if report_path else data_path.with_suffix(data_path.suffix + ".report.json")
    if not report_path.is_file():
        raise ValueError(f"evaluation audit report is missing: {report_path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("status") != "prepared_for_evaluation":
        raise ValueError("evaluation report is not marked prepared_for_evaluation")
    if report.get("prepared_output_sha256") != sha256_file(data_path):
        raise ValueError("evaluation data hash does not match its audit report")
    registry = report.get("source_registry")
    source_ids = report.get("source_ids")
    if not isinstance(registry, dict) or not isinstance(source_ids, list) or not source_ids:
        raise ValueError("evaluation report is missing approved source evidence")
    approved = approved_sources(manifest_path)
    fields = (
        "url", "license", "version", "approval_status", "attribution_required",
        "allowed_record_licenses", "license_url", "rights_holder", "snapshot_sha256",
        "acquired_at", "training_use", "commercial_use", "privacy_review",
        "provenance_review", "reviewer", "reviewed_at", "languages",
    )
    for source_id in source_ids:
        current = approved.get(source_id)
        snapshot = registry.get(source_id)
        if current is None or not isinstance(snapshot, dict):
            raise ValueError(f"evaluation source {source_id!r} is not currently approved")
        for field in fields:
            default = False if field == "attribution_required" else None
            if current.get(field, default) != snapshot.get(field, default):
                raise ValueError(f"evaluation source registry changed for {source_id!r}: {field}")
    return report, sha256_file(report_path)


def load_evaluation_records(path):
    """Load held-out JSONL records; each document belongs to exactly one language."""
    records = []
    document_languages = {}
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {line_no}: invalid JSON") from exc
            if not isinstance(item, dict):
                raise ValueError(f"line {line_no}: expected a JSON object")
            text = item.get("text")
            language = item.get("language")
            document_id = item.get("document_id")
            split = item.get("split")
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"line {line_no}: non-empty text is required")
            if not isinstance(language, str) or not LANGUAGE_TAG.fullmatch(language):
                raise ValueError(f"line {line_no}: language must be a BCP-47-style tag")
            if not isinstance(document_id, str) or not document_id.strip():
                raise ValueError(f"line {line_no}: document_id is required")
            if split != "test":
                raise ValueError(f"line {line_no}: evaluation records must use split='test'")
            previous = document_languages.setdefault(document_id, language)
            if previous != language:
                raise ValueError(f"document {document_id!r} appears under multiple languages")
            records.append({"text": text.strip(), "language": language, "document_id": document_id})
    if not records:
        raise ValueError("evaluation dataset contains no records")
    return records


def _perplexity(mean_nll):
    try:
        return math.exp(mean_nll)
    except OverflowError:
        return float("inf")


@torch.no_grad()
def evaluate_records(model, tokenizer, records, device="cpu"):
    """Return token-weighted NLL and perplexity globally and per language."""
    model.eval()
    totals = defaultdict(lambda: {"nll_sum": 0.0, "tokens": 0, "documents": set()})
    block_size = model.config.block_size

    for record in records:
        ids = tokenizer.encode(record["text"], add_bos=True, add_eos=True)
        if len(ids) < 2:
            continue
        bucket = totals[record["language"]]
        bucket["documents"].add(record["document_id"])
        for start in range(0, len(ids) - 1, block_size):
            target_count = min(block_size, len(ids) - start - 1)
            x_ids = ids[start : start + target_count]
            y_ids = ids[start + 1 : start + target_count + 1]
            if not x_ids or not y_ids:
                continue
            x = torch.tensor([x_ids], dtype=torch.long, device=device)
            y = torch.tensor([y_ids], dtype=torch.long, device=device)
            _, loss = model(x, y)
            count = y.numel()
            bucket["nll_sum"] += float(loss.item()) * count
            bucket["tokens"] += count

    def summarize(bucket):
        count = bucket["tokens"]
        if count == 0:
            raise ValueError("evaluation produced no target tokens")
        mean_nll = bucket["nll_sum"] / count
        return {
            "documents": len(bucket["documents"]),
            "tokens": count,
            "mean_nll_nats_per_token": mean_nll,
            "perplexity": _perplexity(mean_nll),
        }

    per_language = {
        language: summarize(bucket)
        for language, bucket in sorted(totals.items())
    }
    combined = {
        "nll_sum": sum(item["nll_sum"] for item in totals.values()),
        "tokens": sum(item["tokens"] for item in totals.values()),
        "documents": set().union(*(item["documents"] for item in totals.values())),
    }
    overall = summarize(combined)
    return {"overall": overall, "per_language": per_language}


def run_evaluation(checkpoint_path, data_path, output_path, manifest_path, report_path=None, device_name="cpu"):
    checkpoint_path = Path(checkpoint_path)
    data_path = Path(data_path)
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    if checkpoint.get("weights_origin") != "random_initialization":
        raise ValueError("checkpoint provenance does not confirm ALPHA random initialization")
    if int(checkpoint.get("steps", 0)) < 1:
        raise ValueError("checkpoint has no completed training steps")
    tokenizer_path = checkpoint_path.parent / checkpoint.get("tokenizer_file", "")
    if not tokenizer_path.is_file() or sha256_file(tokenizer_path) != checkpoint.get("tokenizer_sha256"):
        raise ValueError("checkpoint tokenizer artifact is missing or its SHA-256 does not match")
    if checkpoint.get("training_data_sha256") is None or checkpoint.get("prepared_report_sha256") is None:
        raise ValueError("checkpoint is missing training-data provenance")
    config = ModelConfig(**checkpoint["config"])
    model = AlphaLanguageModel(config)
    model.load_state_dict(checkpoint["model_state"])
    device = torch.device(device_name)
    model.to(device)
    tokenizer = AlphaBPETokenizer.from_file(tokenizer_path)
    audit, audit_sha256 = validate_evaluation_audit(data_path, manifest_path, report_path)
    records = load_evaluation_records(data_path)
    metrics = evaluate_records(model, tokenizer, records, device=device)
    result = {
        "schema_version": 1,
        "evaluation": "held_out_next_token_language_model",
        "checkpoint_sha256": sha256_file(checkpoint_path),
        "evaluation_data_sha256": sha256_file(data_path),
        "evaluation_audit_sha256": audit_sha256,
        "evaluation_source_ids": audit["source_ids"],
        "tokenizer_sha256": checkpoint["tokenizer_sha256"],
        "weights_origin": checkpoint["weights_origin"],
        "training_steps": int(checkpoint["steps"]),
        "device": str(device),
        "language_count": len(metrics["per_language"]),
        "metrics": metrics,
        "limitations": [
            "Perplexity measures next-token prediction, not translation or conversational quality.",
            "Scores are comparable only with the same tokenizer, preprocessing, and evaluation protocol.",
            "A language is not validated merely because it appears in the report; adequate representative test data and human review are required.",
        ],
    }
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(output_path.name + ".tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(output_path)
    return result


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--data", required=True, help="audited JSONL with text, language, document_id, split=test")
    parser.add_argument("--manifest", required=True, help="approved source manifest for evaluation data")
    parser.add_argument("--audit-report", default=None, help="optional evaluation audit report path")
    parser.add_argument("--output", default="reports/multilingual-evaluation.json")
    parser.add_argument("--device", default="cpu")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    print(json.dumps(run_evaluation(args.checkpoint, args.data, args.output, args.manifest, args.audit_report, args.device),
                     ensure_ascii=False, indent=2))
