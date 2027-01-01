"""Train-from-scratch byte-level BPE tokenizer for ALPHA's own training corpus."""
from pathlib import Path

from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers


class AlphaBPETokenizer:
    """A byte-level BPE tokenizer whose vocabulary and merges are learned locally."""

    unk_token = "[UNK]"
    bos_token = "[BOS]"
    eos_token = "[EOS]"
    pad_token = "[PAD]"

    def __init__(self, backend):
        self.backend = backend
        self.unk_id = self._required_id(self.unk_token)
        self.bos_id = self._required_id(self.bos_token)
        self.eos_id = self._required_id(self.eos_token)
        self.pad_id = self._required_id(self.pad_token)

    def _required_id(self, token):
        token_id = self.backend.token_to_id(token)
        if token_id is None:
            raise ValueError(f"tokenizer is missing required token {token}")
        return token_id

    @property
    def vocab_size(self):
        return self.backend.get_vocab_size(with_added_tokens=True)

    @classmethod
    def train_from_text(cls, text, vocab_size=8192, min_frequency=2):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("tokenizer training text must be a non-empty string")
        if vocab_size < 260:
            raise ValueError("vocab_size must be at least 260 for byte alphabet and special tokens")
        if min_frequency < 1:
            raise ValueError("min_frequency must be positive")

        backend = Tokenizer(models.BPE(unk_token=cls.unk_token))
        backend.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
        backend.decoder = decoders.ByteLevel()

        special_tokens = [
            cls.unk_token,
            cls.bos_token,
            cls.eos_token,
            cls.pad_token,
        ]
        trainer = trainers.BpeTrainer(
            vocab_size=vocab_size,
            min_frequency=min_frequency,
            special_tokens=special_tokens,
            initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
            show_progress=False,
        )
        lines = [line for line in text.splitlines() if line.strip()]
        if not lines:
            raise ValueError("no non-empty training lines were found")
        backend.train_from_iterator(lines, trainer=trainer)
        return cls(backend)

    @classmethod
    def from_file(cls, path):
        return cls(Tokenizer.from_file(str(path)))

    def encode(self, text, add_bos=True, add_eos=False):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        ids = self.backend.encode(text).ids
        if add_bos:
            ids.insert(0, self.bos_id)
        if add_eos:
            ids.append(self.eos_id)
        return ids

    def decode(self, ids):
        return self.backend.decode([int(token_id) for token_id in ids], skip_special_tokens=True)

    def save(self, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        self.backend.save(str(target))
        return target
