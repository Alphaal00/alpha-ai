"""ALPHA byte-fallback BPE tokenizer trained only on owner-provided corpus text.

IDs 0..255 are UTF-8 bytes, 256/257 are BOS/EOS, and learned merges start
at 258. The byte fallback guarantees lossless encoding for unseen text.
"""
from collections import Counter

BOS_ID = 256
EOS_ID = 257
BASE_VOCAB_SIZE = 258
VOCAB_SIZE = BASE_VOCAB_SIZE  # backwards-compatible byte-only vocabulary


class AlphaBPETokenizer:
    def __init__(self, merges=None):
        self.merges = [tuple(map(int, pair)) for pair in (merges or [])]
        self._pieces = {index: bytes([index]) for index in range(256)}
        self._pieces[BOS_ID] = b""
        self._pieces[EOS_ID] = b""
        self._merge_ranks = {}
        for offset, pair in enumerate(self.merges):
            left, right = pair
            if left not in self._pieces or right not in self._pieces:
                raise ValueError("invalid BPE merge: token dependency is missing")
            token_id = BASE_VOCAB_SIZE + offset
            self._pieces[token_id] = self._pieces[left] + self._pieces[right]
            self._merge_ranks[pair] = token_id

    @property
    def vocab_size(self):
        return BASE_VOCAB_SIZE + len(self.merges)

    @classmethod
    def train(cls, texts, vocab_size=2048, min_frequency=2):
        if vocab_size < BASE_VOCAB_SIZE or vocab_size > 65536:
            raise ValueError("vocab_size must be between 258 and 65536")
        if min_frequency < 2:
            raise ValueError("min_frequency must be at least 2")
        sequences = []
        for text in texts:
            if not isinstance(text, str):
                raise TypeError("all tokenizer training samples must be strings")
            raw = text.encode("utf-8")
            if raw:
                sequences.append(list(raw))
        if not sequences:
            raise ValueError("tokenizer training corpus is empty")

        merges = []
        while BASE_VOCAB_SIZE + len(merges) < vocab_size:
            counts = Counter()
            for sequence in sequences:
                counts.update(zip(sequence, sequence[1:]))
            if not counts:
                break
            pair, frequency = counts.most_common(1)[0]
            if frequency < min_frequency:
                break
            new_id = BASE_VOCAB_SIZE + len(merges)
            merges.append(pair)
            updated = []
            for sequence in sequences:
                result = []
                index = 0
                while index < len(sequence):
                    if (index + 1 < len(sequence)
                            and sequence[index] == pair[0]
                            and sequence[index + 1] == pair[1]):
                        result.append(new_id)
                        index += 2
                    else:
                        result.append(sequence[index])
                        index += 1
                updated.append(result)
            sequences = updated
        return cls(merges)

    def encode(self, text, add_bos=True, add_eos=True):
        if not isinstance(text, str):
            raise TypeError("text must be str")
        tokens = list(text.encode("utf-8"))
        for pair, token_id in self._merge_ranks.items():
            merged = []
            index = 0
            while index < len(tokens):
                if (index + 1 < len(tokens) and tokens[index] == pair[0]
                        and tokens[index + 1] == pair[1]):
                    merged.append(token_id)
                    index += 2
                else:
                    merged.append(tokens[index])
                    index += 1
            tokens = merged
        if add_bos:
            tokens.insert(0, BOS_ID)
        if add_eos:
            tokens.append(EOS_ID)
        return tokens

    def decode(self, tokens, skip_special=True):
        output = bytearray()
        for value in tokens:
            token = int(value)
            if token in (BOS_ID, EOS_ID):
                if not skip_special:
                    output.extend(b"<BOS>" if token == BOS_ID else b"<EOS>")
                continue
            piece = self._pieces.get(token)
            if piece is None:
                raise ValueError("token ID is outside this tokenizer vocabulary")
            output.extend(piece)
        return output.decode("utf-8", errors="replace")

    def to_dict(self):
        return {"format": "alpha-bpe-v1", "merges": [list(pair) for pair in self.merges]}

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or data.get("format") != "alpha-bpe-v1":
            raise ValueError("unsupported ALPHA tokenizer format")
        merges = data.get("merges")
        if not isinstance(merges, list):
            raise ValueError("tokenizer merges are missing")
        return cls(merges)


def encode(text, add_bos=True, add_eos=True):
    """Legacy byte-tokenizer helper retained for old tests and tools."""
    if not isinstance(text, str):
        raise TypeError("text must be str")
    tokens = list(text.encode("utf-8"))
    if add_bos:
        tokens.insert(0, BOS_ID)
    if add_eos:
        tokens.append(EOS_ID)
    return tokens


def decode(tokens, skip_special=True):
    """Legacy byte-tokenizer decoder retained for old tools."""
    data = bytearray()
    for token in tokens:
        token = int(token)
        if 0 <= token <= 255:
            data.append(token)
        elif token == BOS_ID or token == EOS_ID:
            if not skip_special:
                data.extend(b"<BOS>" if token == BOS_ID else b"<EOS>")
        else:
            raise ValueError("legacy byte tokenizer cannot decode learned BPE IDs")
    return data.decode("utf-8", errors="replace")
