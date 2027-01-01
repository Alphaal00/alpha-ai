"""ALPHA neural intent classifier, trained from random initialization.

This is a compact five-intent classifier, not a general-purpose language model.
It uses word and character n-gram features, a one-hidden-layer MLP, deterministic
SGD, held-out evaluation, and JSON weight persistence. No pretrained weights,
third-party packages, or remote model APIs are used.
"""
import json
import math
import random
import re
from pathlib import Path

MODEL_PATH = Path(__file__).with_name("alpha_neural_model.json")
LABELS = ["greeting", "thanks", "identity", "help", "wellbeing"]

# Original Persian-first examples. Keep examples short and varied; add new
# examples only after checking that they are not duplicates of validation data.
TRAINING = [
    ("سلام", "greeting"), ("درود", "greeting"), ("صبح بخیر", "greeting"),
    ("سلام آلفا", "greeting"), ("عصر بخیر", "greeting"), ("hello", "greeting"),
    ("hi alpha", "greeting"), ("سلام خوبی", "greeting"),
    ("سلام، حالت خوبه؟", "greeting"), ("وقت بخیر", "greeting"),
    ("شب بخیر", "greeting"), ("خوش آمدی", "greeting"),
    ("سلام به تو", "greeting"), ("درود بر تو", "greeting"),
    ("سلام مجدد", "greeting"), ("هی آلفا", "greeting"),
    ("ممنون", "thanks"), ("مرسی", "thanks"), ("سپاسگزارم", "thanks"),
    ("خیلی ممنون", "thanks"), ("تشکر", "thanks"), ("thank you", "thanks"),
    ("از لطفت ممنونم", "thanks"), ("دستت درد نکند", "thanks"),
    ("سپاس", "thanks"), ("متشکرم", "thanks"), ("واقعا ممنون", "thanks"),
    ("دمت گرم", "thanks"), ("مرسی از کمکت", "thanks"),
    ("از راهنمایی ات ممنونم", "thanks"), ("خیلی لطف کردی", "thanks"),
    ("تو کی هستی", "identity"), ("اسمت چیه", "identity"),
    ("خودت را معرفی کن", "identity"), ("درباره خودت بگو", "identity"),
    ("who are you", "identity"), ("نام تو چیست", "identity"),
    ("تو چی هستی", "identity"), ("هویتت چیست", "identity"),
    ("اسم تو چیست", "identity"), ("خودت کی هستی", "identity"),
    ("معرفی خودت", "identity"), ("تو را چه صدا کنم", "identity"),
    ("از کجا آمده ای", "identity"), ("درباره آلفا توضیح بده", "identity"),
    ("نام سامانه چیست", "identity"), ("کمک", "help"), ("راهنما", "help"),
    ("چه کارهایی بلدی", "help"), ("فرمان ها چیست", "help"),
    ("چطور استفاده کنم", "help"), ("help me", "help"),
    ("راهنمایی کن", "help"), ("امکاناتت چیست", "help"),
    ("چگونه کار می کنی", "help"), ("دستورها را نشان بده", "help"),
    ("چه قابلیت هایی داری", "help"), ("روش استفاده چیست", "help"),
    ("لیست فرمان ها", "help"), ("بیشتر توضیح بده", "help"),
    ("از کجا شروع کنم", "help"), ("خوبی", "wellbeing"),
    ("حالت چطوره", "wellbeing"), ("چطوری", "wellbeing"),
    ("اوضاعت چطوره", "wellbeing"), ("are you okay", "wellbeing"),
    ("حالت خوبه", "wellbeing"), ("همه چیز روبراهه", "wellbeing"),
    ("خوب کار می کنی", "wellbeing"), ("چه خبر", "wellbeing"),
    ("امروز چطوری", "wellbeing"), ("خسته نباشی", "wellbeing"),
    ("وضع خودت چطوره", "wellbeing"), ("خوب هستی", "wellbeing"),
    ("همه چی خوبه", "wellbeing"), ("اوضاع چطوره", "wellbeing"),
]

def tokenize(text):
    return re.findall(r"[\wآ-ی]+", text.lower(), flags=re.UNICODE)

def _features(text):
    """Word unigrams plus character n-grams; deterministic and Persian-friendly."""
    words = tokenize(text)
    result = []
    result.extend("w:" + word for word in words)
    result.extend("b:" + words[i] + "_" + words[i + 1]
                  for i in range(len(words) - 1))
    normalized = " ".join(words)
    padded = "^" + normalized + "$"
    for size in (2, 3, 4):
        result.extend("c" + str(size) + ":" + padded[i:i + size]
                      for i in range(max(0, len(padded) - size + 1)))
    return result

def _softmax(logits):
    peak = max(logits)
    values = [math.exp(max(-60.0, value - peak)) for value in logits]
    total = sum(values) or 1.0
    return [value / total for value in values]

def _vectorize(text, vocab):
    counts = {}
    for feature in _features(text):
        index = vocab.get(feature)
        if index is not None:
            counts[index] = counts.get(index, 0.0) + 1.0
    norm = math.sqrt(sum(value * value for value in counts.values())) or 1.0
    return [(index, value / norm) for index, value in counts.items()]

def _make_model(examples, seed, epochs, learning_rate, hidden_size=24):
    vocab = sorted({feature for sentence, _ in examples
                    for feature in _features(sentence)})
    wi = {feature: i for i, feature in enumerate(vocab)}
    li = {label: i for i, label in enumerate(LABELS)}
    vectors = [(_vectorize(sentence, wi), li[label])
               for sentence, label in examples]
    rng = random.Random(seed)
    input_size = len(vocab)
    # One hidden layer with tanh activation; every parameter starts randomly.
    w1 = [[rng.uniform(-0.035, 0.035) for _ in range(input_size)]
          for _ in range(hidden_size)]
    b1 = [0.0] * hidden_size
    w2 = [[rng.uniform(-0.035, 0.035) for _ in range(hidden_size)]
          for _ in LABELS]
    b2 = [0.0] * len(LABELS)

    for _ in range(epochs):
        rng.shuffle(vectors)
        for sparse_x, target in vectors:
            hidden = []
            for h in range(hidden_size):
                z = b1[h] + sum(w1[h][i] * value for i, value in sparse_x)
                hidden.append(math.tanh(z))
            probs = _softmax([
                b2[k] + sum(w2[k][h] * hidden[h] for h in range(hidden_size))
                for k in range(len(LABELS))
            ])
            output_delta = [
                probs[k] - (1.0 if k == target else 0.0)
                for k in range(len(LABELS))
            ]
            hidden_delta = [
                (1.0 - hidden[h] * hidden[h]) *
                sum(output_delta[k] * w2[k][h] for k in range(len(LABELS)))
                for h in range(hidden_size)
            ]
            for k in range(len(LABELS)):
                for h in range(hidden_size):
                    w2[k][h] -= learning_rate * output_delta[k] * hidden[h]
                b2[k] -= learning_rate * output_delta[k]
            for h in range(hidden_size):
                for i, value in sparse_x:
                    w1[h][i] -= learning_rate * hidden_delta[h] * value
                b1[h] -= learning_rate * hidden_delta[h]

    return {
        "format": 2, "architecture": "sparse word+char ngrams -> tanh MLP -> softmax",
        "labels": list(LABELS), "vocab": vocab, "hidden_size": hidden_size,
        "w1": w1, "b1": b1, "w2": w2, "b2": b2,
        "training_examples": len(examples), "epochs": epochs, "seed": seed,
    }

def _predict_with_model(text, model):
    if model.get("format") != 2:
        return None, 0.0
    vocab = {feature: i for i, feature in enumerate(model["vocab"])}
    sparse_x = _vectorize(text, vocab)
    if not sparse_x:
        return None, 0.0
    hidden = []
    for h in range(model["hidden_size"]):
        z = model["b1"][h] + sum(
            model["w1"][h][i] * value for i, value in sparse_x
        )
        hidden.append(math.tanh(z))
    probs = _softmax([
        model["b2"][k] + sum(
            model["w2"][k][h] * hidden[h] for h in range(model["hidden_size"])
        )
        for k in range(len(model["labels"]))
    ])
    best = max(range(len(probs)), key=probs.__getitem__)
    return model["labels"][best], probs[best]

def train(seed=17, epochs=180, learning_rate=0.035, examples=None):
    """Train a fresh MLP from random weights; no pretrained model is loaded."""
    return _make_model(list(examples or TRAINING), seed, epochs, learning_rate)

def evaluate(seed=23, epochs=180):
    """Evaluate on a deterministic held-out split not used for gradient updates."""
    shuffled = list(TRAINING)
    random.Random(seed).shuffle(shuffled)
    validation = [item for index, item in enumerate(shuffled) if index % 5 == 0]
    training = [item for index, item in enumerate(shuffled) if index % 5 != 0]
    model = train(seed=seed, epochs=epochs, examples=training)
    correct = 0
    per_label = {label: {"correct": 0, "total": 0} for label in LABELS}
    for sentence, expected in validation:
        predicted, _ = _predict_with_model(sentence, model)
        per_label[expected]["total"] += 1
        if predicted == expected:
            correct += 1
            per_label[expected]["correct"] += 1
    return {
        "accuracy": correct / max(1, len(validation)),
        "correct": correct, "total": len(validation),
        "per_label": per_label,
    }

def save_model(model, path=MODEL_PATH):
    Path(path).write_text(
        json.dumps(model, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

def load_model(path=MODEL_PATH):
    try:
        model = json.loads(Path(path).read_text(encoding="utf-8"))
        if model.get("format") == 2:
            return model
    except (OSError, ValueError, AttributeError):
        pass
    return None

def predict(text, model=None):
    """Return (intent, confidence); unknown vocabulary is never forced."""
    model = model or load_model()
    if not model:
        model = train()
        save_model(model)
    known_words = set(model["vocab"])
    if not any("w:" + word in known_words for word in tokenize(text)):
        return None, 0.0
    return _predict_with_model(text, model)

if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    model = train()
    save_model(model)
    print("Saved fresh ALPHA neural weights to", MODEL_PATH)
