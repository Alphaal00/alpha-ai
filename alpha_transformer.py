"""Small from-scratch causal Transformer prototype for ALPHA.

Research code: one attention head and one block, trained from random initialization.
It is not a production LLM. NumPy is the only runtime dependency.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np


class AlphaTransformer:
    FORMAT_VERSION = 1

    def __init__(self, vocab_size, context_size=32, d_model=32, d_ff=64, seed=7):
        if min(vocab_size, context_size, d_model, d_ff) < 1:
            raise ValueError("model dimensions must be positive")
        self.vocab_size, self.context_size = int(vocab_size), int(context_size)
        self.d_model, self.d_ff = int(d_model), int(d_ff)
        rng = np.random.default_rng(seed)
        scale = 1.0 / np.sqrt(d_model)
        self.p = {
            "tok": rng.normal(0, scale, (vocab_size, d_model)),
            "pos": rng.normal(0, scale, (context_size, d_model)),
            "wq": rng.normal(0, scale, (d_model, d_model)),
            "wk": rng.normal(0, scale, (d_model, d_model)),
            "wv": rng.normal(0, scale, (d_model, d_model)),
            "wo": rng.normal(0, scale, (d_model, d_model)),
            "w1": rng.normal(0, scale, (d_model, d_ff)),
            "b1": np.zeros(d_ff),
            "w2": rng.normal(0, 1 / np.sqrt(d_ff), (d_ff, d_model)),
            "b2": np.zeros(d_model),
            "head": rng.normal(0, scale, (d_model, vocab_size)),
            "bh": np.zeros(vocab_size),
        }

    def _forward(self, tokens):
        xids = np.asarray(tokens, dtype=np.int64)
        if xids.ndim != 2 or xids.shape[1] > self.context_size or xids.shape[1] < 1:
            raise ValueError("tokens must be [batch, 1..context_size]")
        if np.any(xids < 0) or np.any(xids >= self.vocab_size):
            raise ValueError("token id outside vocabulary")
        p = self.p
        b, t = xids.shape
        x = p["tok"][xids] + p["pos"][None, :t, :]
        q, k, v = x @ p["wq"], x @ p["wk"], x @ p["wv"]
        scores = q @ np.swapaxes(k, 1, 2) / np.sqrt(self.d_model)
        mask = np.triu(np.ones((t, t), dtype=bool), 1)
        scores = np.where(mask[None, :, :], -1e9, scores)
        scores -= scores.max(axis=-1, keepdims=True)
        att = np.exp(scores)
        att /= att.sum(axis=-1, keepdims=True)
        z = att @ v
        r = x + z @ p["wo"]
        u = r @ p["w1"] + p["b1"]
        h = np.tanh(u)
        y = r + h @ p["w2"] + p["b2"]
        logits = y @ p["head"] + p["bh"]
        cache = (xids, x, q, k, v, att, z, r, h, y)
        return logits, cache

    def loss(self, inputs, targets):
        logits, _ = self._forward(inputs)
        targets = np.asarray(targets, dtype=np.int64)
        if targets.shape != logits.shape[:2]:
            raise ValueError("targets must match input batch and sequence dimensions")
        shifted = logits - logits.max(axis=-1, keepdims=True)
        log_probs = shifted - np.log(np.exp(shifted).sum(axis=-1, keepdims=True))
        return float(-log_probs[np.arange(targets.shape[0])[:, None],
                                np.arange(targets.shape[1])[None, :], targets].mean())

    def train_step(self, inputs, targets, learning_rate=0.01):
        if learning_rate <= 0:
            raise ValueError("learning_rate must be positive")
        logits, c = self._forward(inputs)
        xids, x, q, k, v, att, z, r, h, y = c
        targets = np.asarray(targets, dtype=np.int64)
        b, t = targets.shape
        if targets.shape != logits.shape[:2]:
            raise ValueError("targets must match input batch and sequence dimensions")
        shifted = logits - logits.max(axis=-1, keepdims=True)
        probs = np.exp(shifted)
        probs /= probs.sum(axis=-1, keepdims=True)
        loss = float(-np.log(np.maximum(
            probs[np.arange(b)[:, None], np.arange(t)[None, :], targets], 1e-12
        )).mean())
        dl = probs
        dl[np.arange(b)[:, None], np.arange(t)[None, :], targets] -= 1
        dl /= (b * t)
        p = self.p
        g = {}
        g["head"] = y.reshape(-1, self.d_model).T @ dl.reshape(-1, self.vocab_size)
        g["bh"] = dl.sum(axis=(0, 1))
        dy = dl @ p["head"].T
        g["w2"] = h.reshape(-1, self.d_ff).T @ dy.reshape(-1, self.d_model)
        g["b2"] = dy.sum(axis=(0, 1))
        dh = dy @ p["w2"].T
        du = dh * (1 - h * h)
        g["w1"] = r.reshape(-1, self.d_model).T @ du.reshape(-1, self.d_ff)
        g["b1"] = du.sum(axis=(0, 1))
        dr = dy + du @ p["w1"].T
        dz = dr @ p["wo"].T
        g["wo"] = z.reshape(-1, self.d_model).T @ dr.reshape(-1, self.d_model)
        dav = dz @ np.swapaxes(v, 1, 2)
        dv = np.swapaxes(att, 1, 2) @ dz
        ds = att * (dav - (dav * att).sum(axis=-1, keepdims=True))
        ds = np.tril(ds)
        ds /= np.sqrt(self.d_model)
        dq = ds @ k
        dk = np.swapaxes(ds, 1, 2) @ q
        g["wq"] = x.reshape(-1, self.d_model).T @ dq.reshape(-1, self.d_model)
        g["wk"] = x.reshape(-1, self.d_model).T @ dk.reshape(-1, self.d_model)
        g["wv"] = x.reshape(-1, self.d_model).T @ dv.reshape(-1, self.d_model)
        dx = dr + dq @ p["wq"].T + dk @ p["wk"].T + dv @ p["wv"].T
        g["tok"] = np.zeros_like(p["tok"])
        for bi in range(b):
            for ti in range(t):
                g["tok"][xids[bi, ti]] += dx[bi, ti]
        g["pos"] = np.zeros_like(p["pos"])
        g["pos"][:t] = dx.sum(axis=0)
        for name in p:
            p[name] -= learning_rate * g[name]
        return loss

    def generate(self, prompt, max_new_tokens=40, seed=11, temperature=1.0):
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        rng = np.random.default_rng(seed)
        ids = [int(i) for i in prompt]
        for _ in range(max_new_tokens):
            window = ids[-self.context_size:]
            logits, _ = self._forward(np.asarray([window], dtype=np.int64))
            last = logits[0, -1] / temperature
            last -= last.max()
            prob = np.exp(last)
            prob /= prob.sum()
            ids.append(int(rng.choice(self.vocab_size, p=prob)))
        return ids

    def save(self, path):
        data = {"format_version": self.FORMAT_VERSION, "architecture": "one-block single-head causal Transformer",
                "vocab_size": self.vocab_size, "context_size": self.context_size,
                "d_model": self.d_model, "d_ff": self.d_ff,
                "weights": {k: v.tolist() for k, v in self.p.items()}}
        Path(path).write_text(json.dumps(data), encoding="utf-8")

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("format_version") != cls.FORMAT_VERSION:
            raise ValueError("unsupported model format")
        obj = cls(data["vocab_size"], data["context_size"], data["d_model"], data["d_ff"])
        weights = {k: np.asarray(v, dtype=np.float64) for k, v in data["weights"].items()}
        if set(weights) != set(obj.p) or any(weights[k].shape != obj.p[k].shape for k in obj.p):
            raise ValueError("invalid model weight shapes")
        obj.p = weights
        return obj
