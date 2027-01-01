"""Deterministic UTF-8 byte tokenizer; all IDs are defined by this source."""
import torch

class ByteTokenizer:
    vocab_size = 257
    bos_id = 256
    def encode(self, text, add_bos=True):
        ids = list(text.encode("utf-8"))
        return ([self.bos_id] + ids) if add_bos else ids
    def decode(self, ids):
        values = [int(i) for i in ids if 0 <= int(i) < 256]
        return bytes(values).decode("utf-8", errors="replace")
    def tensor(self, text):
        return torch.tensor(self.encode(text), dtype=torch.long)
