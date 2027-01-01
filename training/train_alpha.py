#!/usr/bin/env python3
"""Train ALPHA's own tiny causal language model from random initialization.

No pretrained weights, hosted inference, or external model API are used.
This is a research/training baseline, not a Gemini-scale model.
"""
import argparse
import json
import math
import random
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F


class ByteCharTokenizer:
    """Unicode-character tokenizer with explicit BOS/EOS/UNK symbols."""
    def __init__(self, text):
        chars = sorted(set(text))
        self.itos = ["<pad>", "<bos>", "<eos>", "<unk>"] + chars
        self.stoi = {s: i for i, s in enumerate(self.itos)}

    def encode(self, text):
        unk = self.stoi["<unk>"]
        return [self.stoi["<bos>"]] + [self.stoi.get(c, unk) for c in text] + [self.stoi["<eos>"]]

    def decode(self, ids):
        special = {"<pad>", "<bos>", "<eos>", "<unk>"}
        return "".join(self.itos[i] for i in ids if self.itos[i] not in special)


class CausalBlock(nn.Module):
    def __init__(self, width, heads, dropout):
        super().__init__()
        self.norm1 = nn.LayerNorm(width)
        self.attn = nn.MultiheadAttention(width, heads, dropout=dropout, batch_first=True)
        self.norm2 = nn.LayerNorm(width)
        self.ff = nn.Sequential(
            nn.Linear(width, 4 * width), nn.GELU(),
            nn.Linear(4 * width, width), nn.Dropout(dropout)
        )

    def forward(self, x):
        h = self.norm1(x)
        mask = torch.triu(torch.ones(h.size(1), h.size(1), dtype=torch.bool, device=h.device), diagonal=1)
        x = x + self.attn(h, h, h, attn_mask=mask, need_weights=False)[0]
        return x + self.ff(self.norm2(x))


class AlphaLanguageModel(nn.Module):
    def __init__(self, vocab_size, context, width, heads, layers, dropout):
        super().__init__()
        self.context = context
        self.token = nn.Embedding(vocab_size, width)
        self.position = nn.Embedding(context, width)
        self.blocks = nn.ModuleList([CausalBlock(width, heads, dropout) for _ in range(layers)])
        self.norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, vocab_size, bias=False)
        self.output.weight = self.token.weight

    def forward(self, ids, targets=None):
        _, length = ids.shape
        positions = torch.arange(length, device=ids.device)
        x = self.token(ids) + self.position(positions)[None, :, :]
        for block in self.blocks:
            x = block(x)
        logits = self.output(self.norm(x))
        loss = None if targets is None else F.cross_entropy(
            logits.reshape(-1, logits.size(-1)), targets.reshape(-1), ignore_index=0
        )
        return logits, loss


def batches(data, batch_size, context, device):
    starts = torch.randint(0, len(data) - context - 1, (batch_size,))
    x = torch.stack([data[i:i + context] for i in starts]).to(device)
    y = torch.stack([data[i + 1:i + context + 1] for i in starts]).to(device)
    return x, y


@torch.no_grad()
def evaluate(model, data, batch_size, context, device, steps=20):
    model.eval()
    values = []
    for _ in range(steps):
        x, y = batches(data, batch_size, context, device)
        _, loss = model(x, y)
        values.append(loss.item())
    model.train()
    return sum(values) / len(values)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True, help="UTF-8 plain-text training corpus")
    p.add_argument("--out", default="alpha-model-out")
    p.add_argument("--steps", type=int, default=5000)
    p.add_argument("--context", type=int, default=128)
    p.add_argument("--width", type=int, default=192)
    p.add_argument("--heads", type=int, default=6)
    p.add_argument("--layers", type=int, default=6)
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--seed", type=int, default=7)
    args = p.parse_args()

    if args.context < 8 or args.width % args.heads:
        raise SystemExit("context must be >= 8 and width must be divisible by heads")
    text = Path(args.data).read_text(encoding="utf-8")
    if len(text) < args.context * 4:
        raise SystemExit("Corpus too small: provide a substantially larger, legally usable UTF-8 corpus.")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = ByteCharTokenizer(text)
    encoded = torch.tensor(tokenizer.encode(text), dtype=torch.long)
    split = int(len(encoded) * 0.95)
    train_data, val_data = encoded[:split], encoded[split:]
    if len(val_data) <= args.context + 1:
        raise SystemExit("Validation split too small; add more training text.")

    model = AlphaLanguageModel(len(tokenizer.itos), args.context, args.width,
                               args.heads, args.layers, 0.1).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=0.1)
    for step in range(1, args.steps + 1):
        x, y = batches(train_data, args.batch_size, args.context, device)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        if step == 1 or step % 100 == 0:
            val = evaluate(model, val_data, args.batch_size, args.context, device)
            print(f"step={step} train_loss={loss.item():.4f} val_loss={val:.4f} "
                  f"val_perplexity={math.exp(min(val, 20)):.2f}", flush=True)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    config = {"vocab_size": len(tokenizer.itos), "context": args.context,
              "width": args.width, "heads": args.heads, "layers": args.layers,
              "tokenizer": "unicode-character-v1", "seed": args.seed,
              "pretrained_weights": False}
    torch.save({"config": config, "state_dict": model.cpu().state_dict()}, out / "alpha_model.pt")
    (out / "tokenizer.json").write_text(json.dumps(tokenizer.itos, ensure_ascii=False), encoding="utf-8")
    (out / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved randomly initialized-and-trained ALPHA model to {out.resolve()}")


if __name__ == "__main__":
    main()
