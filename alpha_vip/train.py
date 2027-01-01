"""Train ALPHA's randomly initialized model only from an audited prepared corpus."""
import argparse
import hashlib
import json
import random
from pathlib import Path

import torch
from torch.utils.data import DataLoader, TensorDataset

from .model import AlphaLanguageModel, ModelConfig
from .prepare_corpus import approved_sources, sha256_file
from .tokenizer import AlphaBPETokenizer


def validate_prepared_corpus(data_path, manifest_path, report_path=None):
    """Require a matching preparation report and still-approved source registry."""
    data_path = Path(data_path)
    report_path = Path(report_path) if report_path else data_path.with_suffix(data_path.suffix + ".report.json")
    if not report_path.is_file():
        raise ValueError(f"prepared-corpus report is missing: {report_path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("status") != "prepared_not_trained":
        raise ValueError("corpus report is not marked prepared_not_trained")
    approved = approved_sources(manifest_path)
    actual_data_hash = sha256_file(data_path)
    if report.get("prepared_output_sha256") != actual_data_hash:
        raise ValueError("prepared corpus hash does not match its audit report")

    source_registry = report.get("source_registry")
    source_ids = report.get("source_ids")
    if not isinstance(source_registry, dict) or not isinstance(source_ids, list) or not source_ids:
        raise ValueError("audit report is missing its source registry")
    for source_id in source_ids:
        current = approved.get(source_id)
        snapshot = source_registry.get(source_id)
        if current is None or not isinstance(snapshot, dict):
            raise ValueError(f"source {source_id!r} is no longer approved")
        for field in (
            "url", "license", "version", "approval_status", "attribution_required",
            "allowed_record_licenses", "license_url", "rights_holder", "snapshot_sha256",
            "acquired_at", "training_use", "commercial_use", "privacy_review",
            "provenance_review", "reviewer", "reviewed_at",
        ):
            default = False if field == "attribution_required" else None
            if current.get(field, default) != snapshot.get(field, default):
                raise ValueError(f"source registry changed for {source_id!r}: {field}")
    return report, sha256_file(report_path), actual_data_hash


def load_corpus(path):
    """Read explicit, document-level train/validation/test splits from prepared JSONL."""
    groups = {}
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
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"line {line_no}: expected non-empty string field 'text'")

            document_id = item.get("document_id") or item.get("doc_id")
            if not isinstance(document_id, str) or not document_id.strip():
                raise ValueError(f"line {line_no}: non-empty document_id is required")
            split = item.get("split")
            if not isinstance(split, str) or split not in {"train", "validation", "test"}:
                raise ValueError(f"line {line_no}: prepared records must declare train, validation, or test")

            group = groups.setdefault(document_id, {"texts": [], "split": split})
            if group["split"] != split:
                raise ValueError(f"document {document_id!r} appears in multiple splits")
            group["texts"].append(text.strip())

    if not groups:
        raise ValueError("dataset contains no text records")

    train_groups = [group for group in groups.values() if group["split"] == "train"]
    val_groups = [group for group in groups.values() if group["split"] == "validation"]
    test_groups = [group for group in groups.values() if group["split"] == "test"]
    if not train_groups or not val_groups or not test_groups:
        raise ValueError("prepared corpus must contain document-level train, validation, and test splits")

    train_text = "\n\n".join("\n".join(group["texts"]) for group in train_groups)
    val_text = "\n\n".join("\n".join(group["texts"]) for group in val_groups)
    test_text = "\n\n".join("\n".join(group["texts"]) for group in test_groups)
    return (
        train_text,
        val_text,
        test_text,
        len(train_groups),
        len(val_groups),
        len(test_groups),
    )


def make_batches(token_ids, block_size, batch_size, seed, shuffle=True):
    """Create next-token windows and include the final tail without crossing splits."""
    if len(token_ids) <= block_size + 1:
        raise ValueError(
            f"need at least {block_size + 2} tokens for block_size={block_size}; "
            f"got {len(token_ids)}"
        )
    last_start = len(token_ids) - block_size - 1
    starts = list(range(0, last_start + 1, block_size))
    if not starts or starts[-1] != last_start:
        starts.append(last_start)

    xs, ys = [], []
    for start in starts:
        seq = token_ids[start : start + block_size + 1]
        if len(seq) == block_size + 1:
            xs.append(seq[:-1])
            ys.append(seq[1:])
    if not xs:
        raise ValueError("no complete training windows could be created")
    data = TensorDataset(torch.stack(xs), torch.stack(ys))
    generator = torch.Generator().manual_seed(seed)
    return DataLoader(data, batch_size=batch_size, shuffle=shuffle, generator=generator)


def evaluate(model, loader, device):
    model.eval()
    weighted_loss = 0.0
    token_count = 0
    with torch.no_grad():
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            _, loss = model(x, y)
            count = y.numel()
            weighted_loss += float(loss.item()) * count
            token_count += count
    if token_count == 0:
        raise ValueError("evaluation split produced no tokens")
    return weighted_loss / token_count


def save_checkpoint(
    output,
    model,
    optimizer,
    config,
    tokenizer,
    tokenizer_path,
    tokenizer_sha256,
    audit,
    report_sha256,
    data_sha256,
    training_config,
    args,
    step,
    validation_loss=None,
    test_loss=None,
    training_documents=0,
    validation_documents=0,
    test_documents=0,
):
    """Write a resumable checkpoint atomically so an interrupted write is not published."""
    payload = {
        "model_state": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "config": config.__dict__,
        "tokenizer": "alpha-bytelevel-bpe-v1",
        "tokenizer_file": tokenizer_path.name,
        "tokenizer_sha256": tokenizer_sha256,
        "tokenizer_vocab_size": tokenizer.vocab_size,
        "seed": args.seed,
        "steps": step,
        "validation_loss": validation_loss,
        "test_loss": test_loss,
        "training_documents": training_documents,
        "validation_documents": validation_documents,
        "test_documents": test_documents,
        "training_config": training_config,
        "training_data_sha256": data_sha256,
        "prepared_report_sha256": report_sha256,
        "source_registry": audit["source_registry"],
        "parameter_count": model.parameter_count(),
        "weights_origin": "random_initialization",
        "torch_rng_state": torch.get_rng_state(),
        "cuda_rng_state": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
        "python_rng_state": random.getstate(),
        "resume_note": "Optimizer and RNG states are restored; DataLoader shuffle restarts from the configured seed.",
    }
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    torch.save(payload, temporary)
    temporary.replace(target)


def train(args):
    save_every = getattr(args, "save_every", 500)
    resume_path = getattr(args, "resume", None)
    if args.max_steps < 1 or args.batch_size < 1 or args.log_every < 1 or save_every < 1:
        raise ValueError("max_steps, batch_size, log_every, and save_every must be positive")

    audit, report_sha256, data_sha256 = validate_prepared_corpus(
        args.data, args.manifest, getattr(args, "prepared_report", None)
    )
    random.seed(args.seed)
    torch.manual_seed(args.seed)

    device = torch.device("cuda" if torch.cuda.is_available() and not args.cpu else "cpu")
    (
        train_text,
        val_text,
        test_text,
        train_documents,
        validation_documents,
        test_documents,
    ) = load_corpus(args.data)

    resume_state = None
    if resume_path:
        resume_file = Path(resume_path)
        if not resume_file.is_file():
            raise ValueError(f"resume checkpoint does not exist: {resume_file}")
        resume_state = torch.load(resume_file, map_location="cpu", weights_only=False)
        if resume_state.get("weights_origin") != "random_initialization":
            raise ValueError("resume checkpoint does not declare fresh random initialization")
        if resume_state.get("training_data_sha256") != data_sha256:
            raise ValueError("cannot resume: prepared training data hash changed")
        if resume_state.get("prepared_report_sha256") != report_sha256:
            raise ValueError("cannot resume: preparation audit report changed")
        if resume_state.get("source_registry") != audit["source_registry"]:
            raise ValueError("cannot resume: approved source registry changed")
        old_tokenizer_path = resume_file.parent / resume_state.get("tokenizer_file", "")
        if not old_tokenizer_path.is_file():
            raise ValueError("resume tokenizer artifact is missing")
        if sha256_file(old_tokenizer_path) != resume_state.get("tokenizer_sha256"):
            raise ValueError("resume tokenizer hash does not match the checkpoint")
        tokenizer = AlphaBPETokenizer.from_file(old_tokenizer_path)
        if tokenizer.vocab_size != resume_state.get("tokenizer_vocab_size"):
            raise ValueError("resume tokenizer vocabulary size does not match checkpoint")
    else:
        tokenizer = AlphaBPETokenizer.train_from_text(
            train_text,
            vocab_size=getattr(args, "tokenizer_vocab_size", 8192),
            min_frequency=getattr(args, "tokenizer_min_frequency", 2),
        )

    config = ModelConfig(
        vocab_size=tokenizer.vocab_size,
        block_size=args.block_size,
        d_model=args.d_model,
        n_heads=args.n_heads,
        n_layers=args.n_layers,
        dropout=args.dropout,
    )
    config.validate()

    training_config = {
        "batch_size": args.batch_size,
        "learning_rate": args.learning_rate,
        "weight_decay": 0.1,
    }
    if resume_state:
        if resume_state.get("config") != config.__dict__:
            raise ValueError("cannot resume with a different model configuration")
        previous_training_config = resume_state.get("training_config", {})
        if previous_training_config != training_config:
            raise ValueError("cannot resume with a different batch size or optimizer learning rate")

    train_ids = torch.tensor(tokenizer.encode(train_text, add_eos=True), dtype=torch.long)
    val_ids = torch.tensor(tokenizer.encode(val_text, add_eos=True), dtype=torch.long)
    test_ids = torch.tensor(tokenizer.encode(test_text, add_eos=True), dtype=torch.long)

    train_block = min(config.block_size, len(train_ids) - 2)
    val_block = min(config.block_size, len(val_ids) - 2)
    test_block = min(config.block_size, len(test_ids) - 2)
    if train_block < 2 or val_block < 2 or test_block < 2:
        raise ValueError("train, validation, and test splits must each contain at least three tokens")
    train_loader = make_batches(train_ids, train_block, args.batch_size, args.seed, shuffle=True)
    val_loader = make_batches(val_ids, val_block, args.batch_size, args.seed, shuffle=False)
    test_loader = make_batches(test_ids, test_block, args.batch_size, args.seed, shuffle=False)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    tokenizer_path = output.with_suffix(output.suffix + ".tokenizer.json")
    tokenizer.save(tokenizer_path)
    tokenizer_sha256 = sha256_file(tokenizer_path)

    model = AlphaLanguageModel(config).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=args.learning_rate, weight_decay=training_config["weight_decay"]
    )
    step = 0
    if resume_state:
        model.load_state_dict(resume_state["model_state"])
        optimizer.load_state_dict(resume_state["optimizer_state"])
        step = int(resume_state["steps"])
        if step < 0:
            raise ValueError("resume checkpoint has an invalid step counter")
        if resume_state.get("torch_rng_state") is not None:
            torch.set_rng_state(resume_state["torch_rng_state"])
        if device.type == "cuda" and resume_state.get("cuda_rng_state") is not None:
            torch.cuda.set_rng_state_all(resume_state["cuda_rng_state"])
        if resume_state.get("python_rng_state") is not None:
            random.setstate(resume_state["python_rng_state"])

    model.train()
    while step < args.max_steps:
        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            _, loss = model(x, y)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            step += 1
            if step % args.log_every == 0 or step == 1:
                print(f"step={step} train_loss={loss.item():.4f} device={device}")
            if step % save_every == 0:
                save_checkpoint(
                    output, model, optimizer, config, tokenizer, tokenizer_path,
                    tokenizer_sha256, audit, report_sha256, data_sha256,
                    training_config, args, step,
                    training_documents=train_documents,
                    validation_documents=validation_documents,
                    test_documents=test_documents,
                )
            if step >= args.max_steps:
                break

    validation_loss = evaluate(model, val_loader, device)
    test_loss = evaluate(model, test_loader, device)
    save_checkpoint(
        output, model, optimizer, config, tokenizer, tokenizer_path,
        tokenizer_sha256, audit, report_sha256, data_sha256,
        training_config, args, step, validation_loss, test_loss,
        training_documents=train_documents,
        validation_documents=validation_documents,
        test_documents=test_documents,
    )
    print(
        json.dumps(
            {
                "checkpoint": str(output),
                "tokenizer": str(tokenizer_path),
                "tokenizer_vocab_size": tokenizer.vocab_size,
                "steps": step,
                "validation_loss": validation_loss,
                "test_loss": test_loss,
                "parameters": model.parameter_count(),
                "training_documents": train_documents,
                "validation_documents": validation_documents,
                "test_documents": test_documents,
                "device": str(device),
                "resumed": bool(resume_state),
            },
            ensure_ascii=False,
        )
    )
    return output


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, help="prepared JSONL from prepare_corpus")
    parser.add_argument("--manifest", required=True, help="approved data-source manifest")
    parser.add_argument("--prepared-report", default=None, help="optional audit report path")
    parser.add_argument("--output", default="checkpoints/alpha-7.1-vip.pt")
    parser.add_argument("--resume", default=None, help="resume from an audited ALPHA checkpoint")
    parser.add_argument("--block-size", type=int, default=128)
    parser.add_argument("--d-model", type=int, default=128)
    parser.add_argument("--n-heads", type=int, default=4)
    parser.add_argument("--n-layers", type=int, default=4)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-steps", type=int, default=1000, help="total target steps, not additional steps")
    parser.add_argument("--save-every", type=int, default=500)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--tokenizer-vocab-size", type=int, default=8192)
    parser.add_argument("--tokenizer-min-frequency", type=int, default=2)
    parser.add_argument("--log-every", type=int, default=50)
    parser.add_argument("--seed", type=int, default=7101)
    parser.add_argument("--cpu", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    train(parse_args())
