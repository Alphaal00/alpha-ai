"""Supervised teacher-to-student training for ALPHA-LM.

Teacher answers supervise next-token prediction, but teacher weights are never
loaded or copied. Student weights are initialized randomly or from a prior
ALPHA-native checkpoint only.
"""
import argparse
import json
import random
from pathlib import Path

import torch

from .distillation import validate_record
from .inference import load_model
from .model import ALPHALM, ModelConfig
from .tokenizer import AlphaBPETokenizer, BOS_ID, EOS_ID


def read_clean_dataset(path):
    samples = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                samples.append(validate_record(row))
            except (json.JSONDecodeError, ValueError, TypeError) as exc:
                raise ValueError(
                    "invalid cleaned dataset row {}: {}".format(line_number, exc)
                ) from exc
    if len(samples) < 2:
        raise ValueError("at least two valid examples are required for train/validation")
    return samples


def encode_supervised_chunks(record, context_length, tokenizer=None):
    """Split long byte-token examples into disjoint context windows.

    Loss is masked for prompt tokens and retained only for response bytes and
    EOS. Disjoint windows cover long responses without counting a target token twice
    merely because UTF-8 byte tokenization uses several tokens per character.
    """
    if context_length < 8:
        raise ValueError("context_length must be at least 8")
    if tokenizer is None:
        prompt_ids = [BOS_ID] + list(record["prompt"].encode("utf-8"))
        response_ids = list(record["response"].encode("utf-8")) + [EOS_ID]
    else:
        prompt_ids = tokenizer.encode(record["prompt"], add_bos=True, add_eos=False)
        response_ids = tokenizer.encode(record["response"], add_bos=False, add_eos=True)
    full = prompt_ids + response_ids
    response_start = len(prompt_ids)
    chunks = []

    for offset in range(0, len(full) - 1, context_length):
        window = full[offset:offset + context_length + 1]
        if len(window) < 2:
            continue
        input_ids = window[:-1]
        targets = window[1:]
        for index in range(len(targets)):
            absolute_target_position = offset + index + 1
            if absolute_target_position < response_start:
                targets[index] = -100
        if any(token != -100 for token in targets):
            chunks.append({"input_ids": input_ids, "targets": targets})

    if not chunks:
        raise ValueError("example has no response tokens to train on")
    return chunks


def encode_supervised_sample(record, context_length, tokenizer=None):
    """Encode a short example that fits in one context window."""
    chunks = encode_supervised_chunks(record, context_length, tokenizer)
    if len(chunks) != 1:
        raise ValueError("example requires multiple context windows")
    return chunks[0]


def collate_batch(samples, device):
    width = max(len(sample["input_ids"]) for sample in samples)
    input_ids = torch.full(
        (len(samples), width), EOS_ID, dtype=torch.long, device=device
    )
    targets = torch.full(
        (len(samples), width), -100, dtype=torch.long, device=device
    )
    for index, sample in enumerate(samples):
        length = len(sample["input_ids"])
        input_ids[index, :length] = torch.tensor(
            sample["input_ids"], dtype=torch.long, device=device
        )
        targets[index, :length] = torch.tensor(
            sample["targets"], dtype=torch.long, device=device
        )
    return input_ids, targets


def train_tokenizer(training_rows, vocab_size):
    """Fit tokenizer only on training examples; validation text must not leak."""
    if not training_rows:
        raise ValueError("training rows are empty")
    return AlphaBPETokenizer.train(
        [row["prompt"] + "\n" + row["response"] for row in training_rows],
        vocab_size=vocab_size,
    )


def validation_loss(model, samples, batch_size, device):
    model.eval()
    weighted_loss = 0.0
    token_count = 0
    with torch.no_grad():
        for start in range(0, len(samples), batch_size):
            batch = samples[start:start + batch_size]
            inputs, targets = collate_batch(batch, device)
            _, loss = model(inputs, targets)
            count = int((targets != -100).sum().item())
            weighted_loss += float(loss.item()) * count
            token_count += count
    model.train()
    if token_count == 0:
        raise ValueError("validation set contains no response targets")
    return weighted_loss / token_count


def train(args):
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    samples = read_clean_dataset(args.dataset)
    random.shuffle(samples)
    validation_count = max(1, int(round(len(samples) * 0.1)))
    validation_count = min(validation_count, len(samples) - 1)
    validation_rows = samples[:validation_count]
    training_rows = samples[validation_count:]

    if args.init_checkpoint:
        device = (
            "cuda" if torch.cuda.is_available() and args.device == "auto"
            else ("cpu" if args.device == "auto" else args.device)
        )
        model = load_model(args.init_checkpoint, device=device)
        config = model.config
        if args.context_length and args.context_length != config.context_length:
            raise ValueError(
                "--context-length must match the supplied ALPHA checkpoint"
            )
        tokenizer = getattr(model, "tokenizer", None)
        initialization = "alpha-checkpoint"
    else:
        device = (
            "cuda" if torch.cuda.is_available() and args.device == "auto"
            else ("cpu" if args.device == "auto" else args.device)
        )
        tokenizer = train_tokenizer(training_rows, vocab_size=args.vocab_size)
        config = ModelConfig(
            vocab_size=tokenizer.vocab_size,
            context_length=args.context_length, d_model=args.d_model,
            n_heads=args.heads, n_kv_heads=args.kv_heads, n_layers=args.layers,
        )
        model = ALPHALM(config).to(device)
        initialization = "random"

    encoded_training = [
        chunk
        for row in training_rows
        for chunk in encode_supervised_chunks(row, config.context_length, tokenizer)
    ]
    encoded_validation = [
        chunk
        for row in validation_rows
        for chunk in encode_supervised_chunks(row, config.context_length, tokenizer)
    ]
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    model.train()

    for step in range(1, args.steps + 1):
        batch = random.choices(encoded_training, k=args.batch_size)
        inputs, targets = collate_batch(batch, device)
        _, loss = model(inputs, targets)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        if step == 1 or step % args.log_every == 0 or step == args.steps:
            val_loss = validation_loss(
                model, encoded_validation, args.batch_size, device
            )
            print(json.dumps({
                "step": step,
                "train_loss": round(float(loss.item()), 6),
                "validation_loss": round(val_loss, 6),
                "device": device,
                "train_examples": len(training_rows),
                "validation_examples": len(validation_rows),
                "train_windows": len(encoded_training),
                "validation_windows": len(encoded_validation),
            }))
            model.train()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = {
        "format": "alpha-lm-v2",
        "config": model.config_dict(),
        "state_dict": model.state_dict(),
        "tokenizer": tokenizer.to_dict() if tokenizer is not None else None,
        "training": {
            "objective": "teacher-response-supervised-next-token",
            "steps": args.steps,
            "seed": args.seed,
            "initialization": initialization,
            "external_pretrained_weights": False,
            "teacher_models": sorted({row["model"] for row in samples}),
            "sample_count": len(samples),
            "train_examples": len(training_rows),
            "validation_examples": len(validation_rows),
            "train_windows": len(encoded_training),
            "validation_windows": len(encoded_validation),
            "tokenizer": "alpha-bpe-v1" if tokenizer is not None else "utf8-byte-v1",
        },
    }
    temporary = output.with_suffix(output.suffix + ".tmp")
    torch.save(checkpoint, temporary)
    temporary.replace(output)
    print("saved={} parameters={} device={}".format(
        output, model.parameter_count(), device
    ))


def main():
    parser = argparse.ArgumentParser(
        description="Train ALPHA-LM from permitted teacher answers"
    )
    parser.add_argument("--dataset", required=True, help="Cleaned JSONL dataset")
    parser.add_argument("--output", default="artifacts/alpha-lm-distilled.pt")
    parser.add_argument("--init-checkpoint", default="")
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--context-length", type=int, default=512)
    parser.add_argument("--d-model", type=int, default=256)
    parser.add_argument("--heads", type=int, default=8)
    parser.add_argument("--kv-heads", type=int, default=2)
    parser.add_argument("--layers", type=int, default=6)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--vocab-size", type=int, default=2048)
    parser.add_argument("--log-every", type=int, default=100)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    args = parser.parse_args()
    if args.steps < 1 or args.batch_size < 1 or args.log_every < 1:
        parser.error("steps, batch-size, and log-every must be positive")
    if args.learning_rate <= 0 or args.context_length < 8:
        parser.error("learning-rate must be positive and context-length >= 8")
    train(args)


if __name__ == "__main__":
    main()
