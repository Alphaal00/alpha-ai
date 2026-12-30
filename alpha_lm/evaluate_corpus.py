"""Evaluate a trained ALPHA-LM checkpoint on the audited, untouched test split.

This is a deterministic next-token language-model metric. It does not claim
instruction-following quality, reasoning ability, factuality, or safety.
"""
import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import torch

from .inference import load_model


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def evaluate_test_corpus(checkpoint_path, test_path, audit_path, output_path=None, device="auto"):
    checkpoint_path = Path(checkpoint_path)
    test_path = Path(test_path)
    audit_path = Path(audit_path)
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if audit.get("format") != "alpha-corpus-audit-v1":
        raise ValueError("unsupported corpus audit format")
    expected = audit.get("outputs", {}).get("test", {}).get("sha256")
    actual = sha256(test_path)
    if not expected or actual != expected:
        raise ValueError("test corpus hash does not match the audit report")

    # Read metadata safely before loading the model; test data must never be
    # marked as a source of gradient updates in the checkpoint provenance.
    payload = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    training = payload.get("training") if isinstance(payload, dict) else None
    if not isinstance(training, dict):
        raise ValueError("checkpoint is missing training provenance")
    if training.get("test_split_used_for_training") is not False:
        raise ValueError("checkpoint does not attest that test split was excluded from training")

    model = load_model(checkpoint_path, device=device)
    tokenizer = getattr(model, "tokenizer", None)
    if tokenizer is None:
        raise ValueError("checkpoint is missing its ALPHA tokenizer")
    text = test_path.read_text(encoding="utf-8")
    token_ids = tokenizer.encode(text, add_bos=True, add_eos=True)
    if len(token_ids) < 3:
        raise ValueError("test corpus is too small to evaluate")
    parameter = next(model.parameters())
    model.eval()
    total_loss = 0.0
    total_tokens = 0
    context = model.config.context_length

    with torch.inference_mode():
        for start in range(0, len(token_ids) - 1, context):
            segment = token_ids[start:start + context + 1]
            if len(segment) < 2:
                continue
            inputs = torch.tensor([segment[:-1]], dtype=torch.long, device=parameter.device)
            targets = torch.tensor([segment[1:]], dtype=torch.long, device=parameter.device)
            _, loss = model(inputs, targets)
            count = targets.numel()
            total_loss += float(loss.item()) * count
            total_tokens += count

    if total_tokens == 0:
        raise ValueError("test corpus contains no evaluable tokens")
    mean_loss = total_loss / total_tokens
    test_sources = [
        source for source in audit.get("sources", [])
        if source.get("split") == "test"
    ]
    report = {
        "format": "alpha-lm-test-evaluation-v1",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "checkpoint_sha256": sha256(checkpoint_path),
        "test_corpus_sha256": actual,
        "audit_sha256": sha256(audit_path),
        "test_sources": len(test_sources),
        "test_source_languages": sorted({source.get("language") for source in test_sources}),
        "test_tokens": total_tokens,
        "next_token_loss": mean_loss,
        "perplexity": math.exp(min(mean_loss, 50.0)),
        "evaluation_split": "test",
        "gradient_updates_performed": False,
        "limitations": [
            "Next-token loss and perplexity do not establish instruction-following quality.",
            "Human-reviewed bilingual capability, factuality, reasoning, safety and robustness benchmarks are still required."
        ],
    }
    if output_path:
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\\n",
            encoding="utf-8",
        )
    return report


def main():
    parser = argparse.ArgumentParser(description="Evaluate ALPHA-LM on the audited held-out test split")
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--test-corpus", required=True)
    parser.add_argument("--corpus-audit", required=True)
    parser.add_argument("--output", default="reports/alpha-lm-test-evaluation.json")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    args = parser.parse_args()
    report = evaluate_test_corpus(
        args.checkpoint, args.test_corpus, args.corpus_audit,
        output_path=args.output, device=args.device,
    )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
