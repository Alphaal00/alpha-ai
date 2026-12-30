"""Train ALPHA-LM v2 from random initialization on audited, source-disjoint corpora.

This command requires a corpus audit produced by alpha_lm.prepare_corpus.
It never imports third-party model weights or calls a remote inference API.
"""
import argparse
import hashlib
import json
import random
from pathlib import Path

import torch

from .model import ALPHALM, ModelConfig
from .tokenizer import AlphaBPETokenizer


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_corpus(path, minimum=1000):
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    if len(text.strip()) < minimum:
        raise ValueError(f"corpus is too small: {path}; need at least {minimum} characters")
    return text


def verify_audit(audit_path, train_path, validation_path, test_path):
    audit_path = Path(audit_path)
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if audit.get("format") != "alpha-corpus-audit-v1":
        raise ValueError("unsupported corpus audit format")
    for split, path in (
        ("train", train_path), ("validation", validation_path), ("test", test_path)
    ):
        expected = audit.get("outputs", {}).get(split, {}).get("sha256")
        if not expected or sha256(path) != expected:
            raise ValueError(f"{split} corpus hash does not match the audit report")
    return {
        "audit_sha256": sha256(audit_path),
        "train_sha256": sha256(train_path),
        "validation_sha256": sha256(validation_path),
        "test_sha256": sha256(test_path),
    }


def make_stream(text, tokenizer):
    return torch.tensor(tokenizer.encode(text), dtype=torch.long)


def sample_batch(stream, batch_size, context_length, device):
    if stream.numel() <= context_length + 1:
        raise ValueError("tokenized corpus must exceed context_length + 1")
    starts = torch.randint(0, stream.numel() - context_length - 1, (batch_size,))
    x = torch.stack([stream[i:i + context_length] for i in starts])
    y = torch.stack([stream[i + 1:i + context_length + 1] for i in starts])
    return x.to(device), y.to(device)


def resolve_device(require_cuda=False):
    """Select the execution device and optionally fail closed without a GPU."""
    if torch.cuda.is_available():
        return torch.device("cuda")
    if require_cuda:
        raise RuntimeError(
            "CUDA GPU is required for this run; refusing to fall back to CPU."
        )
    return torch.device("cpu")


def main():
    parser = argparse.ArgumentParser(description="Train audited ALPHA-LM v2 from scratch")
    parser.add_argument("--corpus", required=True, help="Audited train.txt")
    parser.add_argument("--validation-corpus", required=True, help="Source-disjoint validation.txt")
    parser.add_argument("--test-corpus", required=True, help="Source-disjoint test.txt; never used for updates")
    parser.add_argument("--corpus-audit", required=True, help="corpus-audit.json from prepare_corpus")
    parser.add_argument("--output", default="artifacts/alpha-lm-v2.pt")
    parser.add_argument("--steps", type=int, default=5000)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--context-length", type=int, default=512)
    parser.add_argument("--d-model", type=int, default=256)
    parser.add_argument("--heads", type=int, default=8)
    parser.add_argument("--kv-heads", type=int, default=2)
    parser.add_argument("--layers", type=int, default=6)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--vocab-size", type=int, default=2048)
    parser.add_argument("--min-token-frequency", type=int, default=2)
    parser.add_argument(
        "--require-cuda", action="store_true",
        help="Fail unless a CUDA GPU is available; never fall back to CPU.",
    )
    args = parser.parse_args()
    if args.steps < 1 or args.batch_size < 1:
        parser.error("steps and batch-size must be positive")

    device = resolve_device(require_cuda=args.require_cuda)
    corpus_hashes = verify_audit(
        args.corpus_audit, args.corpus, args.validation_corpus, args.test_corpus
    )
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if device.type == "cuda":
        torch.cuda.manual_seed_all(args.seed)
    train_text = read_corpus(args.corpus)
    validation_text = read_corpus(args.validation_corpus)
    # Fit BPE and model parameters on train only; validation is evaluation-only.
    tokenizer = AlphaBPETokenizer.train(
        [train_text], vocab_size=args.vocab_size,
        min_frequency=args.min_token_frequency,
    )
    train_stream = make_stream(train_text, tokenizer)
    validation_stream = make_stream(validation_text, tokenizer)
    if train_stream.numel() <= args.context_length + 1:
        raise ValueError("training corpus is too short for context_length")
    if validation_stream.numel() <= args.context_length + 1:
        raise ValueError("validation corpus is too short for context_length")

    config = ModelConfig(
        vocab_size=tokenizer.vocab_size,
        context_length=args.context_length,
        d_model=args.d_model,
        n_heads=args.heads,
        n_kv_heads=args.kv_heads,
        n_layers=args.layers,
    )
    model = ALPHALM(config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    model.train()
    for step in range(1, args.steps + 1):
        x, y = sample_batch(train_stream, args.batch_size, args.context_length, device)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        if step == 1 or step % 100 == 0 or step == args.steps:
            model.eval()
            with torch.no_grad():
                vx, vy = sample_batch(
                    validation_stream, min(args.batch_size, 8),
                    args.context_length, device,
                )
                _, validation_loss = model(vx, vy)
            print(json.dumps({
                "step": step,
                "train_loss": round(float(loss.item()), 5),
                "validation_loss": round(float(validation_loss.item()), 5),
                "device": str(device),
            }))
            model.train()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "format": "alpha-lm-v2",
        "config": model.config_dict(),
        "state_dict": model.state_dict(),
        "tokenizer": tokenizer.to_dict(),
        "training": {
            "steps": args.steps,
            "seed": args.seed,
            "train_characters": len(train_text),
            "validation_characters": len(validation_text),
            "corpus_hashes": corpus_hashes,
            "tokenizer": "alpha-bpe-v1",
            "tokenizer_vocab_size": tokenizer.vocab_size,
            "initialization": "random",
            "pretrained_weights": False,
            "test_split_used_for_training": False,
            "device": str(device),
            "gpu_name": torch.cuda.get_device_name(0) if device.type == "cuda" else None,
            "cuda_version": torch.version.cuda if device.type == "cuda" else None,
        },
    }, output)
    print(f"saved={output} parameters={model.parameter_count()} device={device}")


if __name__ == "__main__":
    main()
