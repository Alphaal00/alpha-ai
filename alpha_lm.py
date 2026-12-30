"""Experimental tiny character language model trained from random initialization.

This is a research prototype, not a capable general-purpose conversational LLM.
It uses a character-context embedding MLP and has no pretrained weights/API calls.
"""
import json
import math
import random
from pathlib import Path

DEFAULT_CORPUS = Path(__file__).with_name("data").joinpath("alpha_fa_corpus.txt")
DEFAULT_MODEL = Path(__file__).with_name("alpha_lm_model.json")
CONTEXT = 8

def read_corpus(path=DEFAULT_CORPUS):
    text = Path(path).read_text(encoding="utf-8")
    text = " ".join(text.split())
    if len(text) < CONTEXT + 2:
        raise ValueError("Training corpus is too small")
    return text

def _rand_matrix(rng, rows, cols, scale):
    return [[rng.uniform(-scale, scale) for _ in range(cols)] for _ in range(rows)]

def train(text=None, epochs=8, seed=41, embedding_size=12, hidden_size=24, learning_rate=0.08):
    """Train a next-character neural model using only Python's standard library."""
    if epochs < 1:
        raise ValueError("epochs must be positive")
    text = read_corpus() if text is None else " ".join(text.split())
    if len(text) < CONTEXT + 2:
        raise ValueError("Training corpus is too small")
    alphabet = sorted(set(text))
    ids = {ch: i for i, ch in enumerate(alphabet)}
    encoded = [ids[ch] for ch in text]
    rng = random.Random(seed)
    v = len(alphabet)
    emb = _rand_matrix(rng, v, embedding_size, 0.12)
    w1 = _rand_matrix(rng, CONTEXT * embedding_size, hidden_size, 0.08)
    b1 = [0.0] * hidden_size
    w2 = _rand_matrix(rng, hidden_size, v, 0.08)
    b2 = [0.0] * v
    examples = [(encoded[i-CONTEXT:i], encoded[i]) for i in range(CONTEXT, len(encoded))]
    for _ in range(epochs):
        rng.shuffle(examples)
        for ctx, target in examples:
            x = [emb[c][j] for c in ctx for j in range(embedding_size)]
            hpre = [sum(w1[i][j] * x[i] for i in range(len(x))) + b1[j]
                    for j in range(hidden_size)]
            h = [math.tanh(z) for z in hpre]
            logits = [sum(h[j] * w2[j][k] for j in range(hidden_size)) + b2[k]
                      for k in range(v)]
            peak = max(logits)
            probs = [math.exp(z - peak) for z in logits]
            total = sum(probs)
            probs = [p / total for p in probs]
            dz2 = probs[:]
            dz2[target] -= 1.0
            dh = [sum(w2[j][k] * dz2[k] for k in range(v)) for j in range(hidden_size)]
            dz1 = [dh[j] * (1.0 - h[j] * h[j]) for j in range(hidden_size)]
            dx = [sum(w1[i][j] * dz1[j] for j in range(hidden_size))
                  for i in range(len(x))]
            for j in range(hidden_size):
                for k in range(v):
                    w2[j][k] -= learning_rate * h[j] * dz2[k]
            for k in range(v):
                b2[k] -= learning_rate * dz2[k]
            for i in range(len(x)):
                for j in range(hidden_size):
                    w1[i][j] -= learning_rate * x[i] * dz1[j]
            for j in range(hidden_size):
                b1[j] -= learning_rate * dz1[j]
            for pos, char_id in enumerate(ctx):
                for j in range(embedding_size):
                    emb[char_id][j] -= learning_rate * dx[pos * embedding_size + j]
    return {"format": 1, "architecture": "character-context embedding MLP",
            "context": CONTEXT, "alphabet": alphabet, "embedding": emb,
            "w1": w1, "b1": b1, "w2": w2, "b2": b2,
            "training_characters": len(encoded), "epochs": epochs, "seed": seed}

def save(model, path=DEFAULT_MODEL):
    Path(path).write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")

def load(path=DEFAULT_MODEL):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def generate(model, prompt="آلفا", max_chars=120, temperature=0.8, seed=7):
    if temperature <= 0:
        raise ValueError("temperature must be greater than zero")
    alphabet = model["alphabet"]
    ids = {ch: i for i, ch in enumerate(alphabet)}
    context = model["context"]
    text = "".join(ch for ch in prompt if ch in ids)
    text = (" " * context + text)[-context:]
    rng = random.Random(seed)
    emb, w1, b1, w2, b2 = (model[k] for k in ("embedding", "w1", "b1", "w2", "b2"))
    out = prompt
    for _ in range(max_chars):
        ctx = [ids.get(ch, ids.get(" ", 0)) for ch in text[-context:]]
        x = [emb[c][j] for c in ctx for j in range(len(emb[0]))]
        h = [math.tanh(sum(w1[i][j] * x[i] for i in range(len(x))) + b1[j])
             for j in range(len(b1))]
        logits = [(sum(h[j] * w2[j][k] for j in range(len(h))) + b2[k]) / temperature
                  for k in range(len(alphabet))]
        peak = max(logits)
        weights = [math.exp(z - peak) for z in logits]
        pick = rng.random() * sum(weights)
        idx = 0
        for idx, weight in enumerate(weights):
            pick -= weight
            if pick <= 0:
                break
        ch = alphabet[idx]
        out += ch
        text = (text + ch)[-context:]
    return out
