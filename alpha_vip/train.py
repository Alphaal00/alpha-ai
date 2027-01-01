"""Train ALPHA's randomly initialized causal language model on licensed JSONL text."""
import argparse
import json
import math
import random
from pathlib import Path
import torch
from torch.utils.data import DataLoader, TensorDataset
from .model import AlphaLanguageModel, ModelConfig
from .tokenizer import ByteTokenizer

def load_text(path):
    chunks = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            item = json.loads(line)
            text = item.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"line {line_no}: expected non-empty string field 'text'")
            chunks.append(text.strip())
    if not chunks:
        raise ValueError("dataset contains no text records")
    return "\n\n".join(chunks)

def make_batches(token_ids, block_size, batch_size, seed):
    if len(token_ids) <= block_size + 1:
        raise ValueError(f"need more than {block_size + 1} tokens; got {len(token_ids)}")
    xs, ys = [], []
    for start in range(0, len(token_ids) - block_size - 1, block_size):
        seq = token_ids[start:start + block_size + 1]
        xs.append(seq[:-1]); ys.append(seq[1:])
    data = TensorDataset(torch.stack(xs), torch.stack(ys))
    generator = torch.Generator().manual_seed(seed)
    return DataLoader(data, batch_size=batch_size, shuffle=True, generator=generator)

def train(args):
    random.seed(args.seed); torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() and not args.cpu else "cpu")
    config = ModelConfig(block_size=args.block_size, d_model=args.d_model,
                         n_heads=args.n_heads, n_layers=args.n_layers, dropout=args.dropout)
    text = load_text(args.data)
    ids = ByteTokenizer().encode(text)
    split = max(config.block_size + 2, int(len(ids) * 0.95))
    split = min(split, len(ids) - 1)
    train_ids = torch.tensor(ids[:split], dtype=torch.long)
    val_ids = torch.tensor(ids[split - config.block_size - 1:], dtype=torch.long)
    train_loader = make_batches(train_ids, config.block_size, args.batch_size, args.seed)
    model = AlphaLanguageModel(config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=0.1)
    step = 0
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
            if step >= args.max_steps:
                break
    model.eval()
    with torch.no_grad():
        val_loss = None
        if len(val_ids) > config.block_size:
            vx = val_ids[:config.block_size].unsqueeze(0).to(device)
            vy = val_ids[1:config.block_size + 1].unsqueeze(0).to(device)
            _, loss = model(vx, vy)
            val_loss = float(loss.item())
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model_state": model.state_dict(), "config": config.__dict__,
                "tokenizer": "utf8-byte-v1", "seed": args.seed, "steps": step,
                "validation_loss": val_loss, "training_tokens": len(train_ids),
                "parameter_count": model.parameter_count(),
                "weights_origin": "random_initialization"}, output)
    print(json.dumps({"checkpoint": str(output), "steps": step,
                      "validation_loss": val_loss, "parameters": model.parameter_count(),
                      "device": str(device)}, ensure_ascii=False))

def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", required=True, help="licensed JSONL corpus with one {text: ...} record per line")
    p.add_argument("--output", default="checkpoints/alpha-7.1-vip.pt")
    p.add_argument("--block-size", type=int, default=128)
    p.add_argument("--d-model", type=int, default=128)
    p.add_argument("--n-heads", type=int, default=4)
    p.add_argument("--n-layers", type=int, default=4)
    p.add_argument("--dropout", type=float, default=0.1)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--max-steps", type=int, default=1000)
    p.add_argument("--learning-rate", type=float, default=3e-4)
    p.add_argument("--log-every", type=int, default=50)
    p.add_argument("--seed", type=int, default=7101)
    p.add_argument("--cpu", action="store_true")
    return p.parse_args()

if __name__ == "__main__":
    train(parse_args())
