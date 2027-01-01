"""ALPHA multilingual byte-level BPE tokenizer (research implementation).

UTF-8 byte fallback guarantees lossless round-tripping for any Unicode script.
No pretrained vocabulary or external model is used. Training data provenance is
the caller's responsibility and must be recorded in the dataset manifest.
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path


class AlphaBPETokenizer:
    FORMAT_VERSION = 1

    def __init__(self, merges=()):
        self.merges = [tuple(map(int, pair)) for pair in merges]
        self._rank = {pair: rank for rank, pair in enumerate(self.merges)}
        self._pieces = [bytes([i]) for i in range(256)]
        for left, right in self.merges:
            if left >= len(self._pieces) or right >= len(self._pieces):
                raise ValueError("merge references an unknown token")
            self._pieces.append(self._pieces[left] + self._pieces[right])

    @classmethod
    def train(cls, texts, vocab_size=512, min_frequency=2):
        if not isinstance(texts, (list, tuple)) or not texts:
            raise ValueError("texts must be a non-empty list")
        if vocab_size < 256:
            raise ValueError("vocab_size must be at least 256 for byte fallback")
        if min_frequency < 2:
            raise ValueError("min_frequency must be at least 2")
        sequences = [list(text.encode("utf-8")) for text in texts if isinstance(text, str) and text.strip()]
        if not sequences:
            raise ValueError("training texts contain no non-empty strings")
        merges = []
        target_merges = vocab_size - 256
        for _ in range(target_merges):
            counts = Counter()
            for seq in sequences:
                counts.update(zip(seq, seq[1:]))
            if not counts:
                break
            best_count = max(counts.values())
            if best_count < min_frequency:
                break
            best_pair = min(pair for pair, count in counts.items() if count == best_count)
            new_id = 256 + len(merges)
            merges.append(best_pair)
            updated = []
            for seq in sequences:
                out, i = [], 0
                while i < len(seq):
                    if i + 1 < len(seq) and (seq[i], seq[i + 1]) == best_pair:
                        out.append(new_id)
                        i += 2
                    else:
                        out.append(seq[i])
                        i += 1
                updated.append(out)
            sequences = updated
        return cls(merges)

    def encode(self, text):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        ids = list(text.encode("utf-8"))
        while len(ids) > 1:
            candidates = [
                (self._rank[(ids[i], ids[i + 1])], i, self._rank[(ids[i], ids[i + 1])])
                for i in range(len(ids) - 1)
                if (ids[i], ids[i + 1]) in self._rank
            ]
            if not candidates:
                break
            _, index, rank = min(candidates)
            ids[index:index + 2] = [256 + rank]
        return ids

    def decode(self, token_ids):
        try:
            raw = b"".join(self._pieces[int(token_id)] for token_id in token_ids)
            return raw.decode("utf-8")
        except (IndexError, ValueError, UnicodeDecodeError, TypeError) as exc:
            raise ValueError("invalid token sequence") from exc

    @property
    def vocab_size(self):
        return len(self._pieces)

    def to_dict(self):
        return {
            "format_version": self.FORMAT_VERSION,
            "algorithm": "byte-level-bpe",
            "vocab_size": self.vocab_size,
            "byte_fallback": True,
            "merges": [list(pair) for pair in self.merges],
        }

    @classmethod
    def from_dict(cls, data):
        if data.get("format_version") != cls.FORMAT_VERSION:
            raise ValueError("unsupported tokenizer format")
        if data.get("algorithm") != "byte-level-bpe":
            raise ValueError("unsupported tokenizer algorithm")
        tokenizer = cls(data.get("merges", []))
        if data.get("vocab_size") != tokenizer.vocab_size:
            raise ValueError("tokenizer vocabulary size mismatch")
        return tokenizer

    def save(self, path):
        Path(path).write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def read_training_texts(paths):
    texts = []
    for path in paths:
        texts.extend(
            line.strip()
            for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    if not texts:
        raise ValueError("no training text found")
    return texts
