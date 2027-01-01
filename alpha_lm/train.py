"""Train ALPHA-LM from random initialization on a lawful owner-provided corpus.

No pretrained weights or remote inference services are loaded. Use a workstation
or cloud GPU for meaningful training; low-memory phones are not training hosts.
"""
import argparse
import json
import random
from pathlib import Path

import torch

from .model import ALPHALM, ModelConfig
from .tokenizer import AlphaBPETokenizer


def read_corpus(path):
    text = Path(path).read_text(encoding="utf-8")
    if len(text.strip()) < 1000:
        raise ValueError("corpus is too small; provide at least 1,000 characters")
    return text


def split_corpus(text, validation_fraction=0.05):
    """Split raw text before tokenizer training to prevent validation leakage."""
    if not 0.0 < validation_fraction < 0.5:
        raise ValueError("validation_fraction must be between 0 and 0.5")
    split_at = int(len(text) * (1.0 - validation_fraction))
    if split_at < 1 or len(text) - split_at < 1:
        raise ValueError("corpus is too small for a train/validation split")
    return text[:split_at], text[split_at:]


def make_stream(text, tokenizer):
    return torch.tensor(tokenizer.encode(text), dtype=torch.long)


def sample_batch(stream, batch_size, context_length, device):
    if stream.numel() <= context_length + 1:
        raise ValueError("tokenized corpus must exceed context_length + 1")
    starts = torch.randint(0, stream.numel() - context_length - 1, (batch_size,))
    x = torch.stack([stream[i:i + context_length] for i in starts])
    y = torch.stack([stream[i + 1:i + context_length + 1] for i in starts])
    return x.to(device), y.to(device)


def main():
    parser = argparse.ArgumentParser(description="Train ALPHA-LM from scratch")
    parser.add_argument("--corpus", required=True)
    parser.add_argument("--output", default="artifacts/alpha-lm.pt")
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
    args = parser.parse_args()
    if args.steps < 1 or args.batch_size < 1:
        parser.error("steps and batch-size must be positive")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    text = read_corpus(args.corpus)
    train_text, validation_text = split_corpus(text)
    # Learn vocabulary merges from training text only. Validation text is never
    # used to fit tokenizer statistics or model parameters.
    tokenizer = AlphaBPETokenizer.train(
        [train_text], vocab_size=args.vocab_size,
        min_frequency=args.min_token_frequency,
    )
    train_stream = make_stream(train_text, tokenizer)
    validation_stream = make_stream(validation_text, tokenizer)
    if train_stream.numel() <= args.context_length + 1:
        raise ValueError(
            "training section is too short after tokenization; provide more corpus text "
            "or reduce --context-length"
        )
    if validation_stream.numel() <= args.context_length + 1:
        raise ValueError(
            "held-out validation section is too short after tokenization; "
            "provide more corpus text or reduce --context-length"
        )

    device = "cuda" if torch.cuda.is_available() else "cpu"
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
                "device": device,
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
            "corpus_characters": len(text),
            "tokenizer": "alpha-bpe-v1",
            "tokenizer_vocab_size": tokenizer.vocab_size,
            "initialization": "random",
            "pretrained_weights": False,
        },
    }, output)
    print(f"saved={output} parameters={model.parameter_count()} device={device}")


if __name__ == "__main__":
    main()
