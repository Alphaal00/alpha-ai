"""Tiny ALPHA neural intent core trained from random initialization.

Pure Python/stdlib implementation. This is a small intent classifier, not a
general-purpose language model. No pretrained weights or external APIs.
"""
import json
import math
import random
import re
from pathlib import Path

MODEL_PATH = Path(__file__).with_name("alpha_neural_model.json")
LABELS = ["greeting", "thanks", "identity", "help", "wellbeing"]
TRAINING = [
    ("سلام", "greeting"), ("درود", "greeting"), ("صبح بخیر", "greeting"),
    ("سلام آلفا", "greeting"), ("عصر بخیر", "greeting"), ("hello", "greeting"),
    ("hi alpha", "greeting"), ("سلام خوبی", "greeting"),
    ("ممنون", "thanks"), ("مرسی", "thanks"), ("سپاسگزارم", "thanks"),
    ("خیلی ممنون", "thanks"), ("تشکر", "thanks"), ("thank you", "thanks"),
    ("تو کی هستی", "identity"), ("اسمت چیه", "identity"),
    ("خودت را معرفی کن", "identity"), ("درباره خودت بگو", "identity"),
    ("who are you", "identity"), ("نام تو چیست", "identity"),
    ("کمک", "help"), ("راهنما", "help"), ("چه کارهایی بلدی", "help"),
    ("فرمان ها چیست", "help"), ("چطور استفاده کنم", "help"),
    ("help me", "help"), ("راهنمایی کن", "help"),
    ("خوبی", "wellbeing"), ("حالت چطوره", "wellbeing"),
    ("چطوری", "wellbeing"), ("اوضاعت چطوره", "wellbeing"),
    ("are you okay", "wellbeing"), ("حالت خوبه", "wellbeing"),
]

def tokenize(text):
    return re.findall(r"[\wآ-ی]+", text.lower(), flags=re.UNICODE)

def train(seed=17, epochs=450, learning_rate=0.18):
    """Train a bag-of-words softmax network from random weights."""
    vocab = sorted({w for sentence, _ in TRAINING for w in tokenize(sentence)})
    wi = {w: i for i, w in enumerate(vocab)}
    li = {label: i for i, label in enumerate(LABELS)}
    examples = []
    for sentence, label in TRAINING:
        x = [0.0] * len(vocab)
        for word in tokenize(sentence):
            if word in wi:
                x[wi[word]] += 1.0
        norm = math.sqrt(sum(v * v for v in x)) or 1.0
        examples.append(([v / norm for v in x], li[label]))

    rng = random.Random(seed)
    weights = [[rng.uniform(-0.08, 0.08) for _ in vocab] for _ in LABELS]
    bias = [0.0] * len(LABELS)
    for _ in range(epochs):
        rng.shuffle(examples)
        for x, target in examples:
            logits = [sum(w * v for w, v in zip(row, x)) + b
                      for row, b in zip(weights, bias)]
            peak = max(logits)
            probs = [math.exp(z - peak) for z in logits]
            total = sum(probs)
            probs = [p / total for p in probs]
            for k in range(len(LABELS)):
                error = probs[k] - (1.0 if k == target else 0.0)
                for j, value in enumerate(x):
                    weights[k][j] -= learning_rate * error * value
                bias[k] -= learning_rate * error

    return {"format": 1, "labels": LABELS, "vocab": vocab,
            "weights": weights, "bias": bias,
            "training_examples": len(TRAINING), "epochs": epochs,
            "seed": seed, "architecture": "bag-of-words -> dense softmax"}

def save_model(model, path=MODEL_PATH):
    Path(path).write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")

def load_model(path=MODEL_PATH):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

def predict(text, model=None):
    model = model or load_model()
    if not model:
        # First-run bootstrap: train locally from random initialization and persist.
        model = train()
        save_model(model)
    vocab = {word: i for i, word in enumerate(model["vocab"])}
    x = [0.0] * len(vocab)
    for word in tokenize(text):
        if word in vocab:
            x[vocab[word]] += 1.0
    norm = math.sqrt(sum(v * v for v in x))
    if norm == 0:
        return None, 0.0
    x = [v / norm for v in x]
    logits = [sum(w * v for w, v in zip(row, x)) + b
              for row, b in zip(model["weights"], model["bias"])]
    peak = max(logits)
    probs = [math.exp(z - peak) for z in logits]
    total = sum(probs)
    probs = [p / total for p in probs]
    best = max(range(len(probs)), key=probs.__getitem__)
    return model["labels"][best], probs[best]
