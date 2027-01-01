import tempfile
import unittest
from pathlib import Path

import torch

from alpha_vip.model import AlphaLanguageModel, ModelConfig
from alpha_vip.tokenizer import AlphaBPETokenizer


class AlphaVipTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(7)
        self.config = ModelConfig(
            vocab_size=257,
            block_size=16,
            d_model=32,
            n_heads=4,
            n_layers=2,
            dropout=0.0,
        )
        self.model = AlphaLanguageModel(self.config)

    def test_forward_and_loss(self):
        x = torch.randint(0, 257, (2, 12))
        y = torch.randint(0, 257, (2, 12))
        logits, loss = self.model(x, y)
        self.assertEqual(tuple(logits.shape), (2, 12, 257))
        self.assertTrue(torch.isfinite(loss).item())

    def test_backward_updates_parameters(self):
        x = torch.randint(0, 257, (2, 12))
        y = torch.randint(0, 257, (2, 12))
        before = self.model.token_embedding.weight.detach().clone()
        _, loss = self.model(x, y)
        loss.backward()
        optimizer = torch.optim.AdamW(self.model.parameters(), lr=1e-3)
        optimizer.step()
        self.assertFalse(torch.equal(before, self.model.token_embedding.weight.detach()))

    def test_rejects_long_context(self):
        with self.assertRaises(ValueError):
            self.model(torch.zeros((1, 17), dtype=torch.long))

    def test_bpe_roundtrip_and_saved_tokenizer(self):
        sample = "ALPHA هوش مصنوعی مستقل است. آموزش فارسی از صفر آغاز می‌شود."
        tokenizer = AlphaBPETokenizer.train_from_text(
            sample + "\n" + sample[::-1], vocab_size=512, min_frequency=1
        )
        encoded = tokenizer.encode(sample, add_eos=True)
        self.assertEqual(encoded[0], tokenizer.bos_id)
        self.assertEqual(encoded[-1], tokenizer.eos_id)
        self.assertEqual(tokenizer.decode(encoded), sample)
        self.assertGreaterEqual(tokenizer.vocab_size, 260)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "alpha-tokenizer.json"
            tokenizer.save(path)
            loaded = AlphaBPETokenizer.from_file(path)
            self.assertEqual(loaded.decode(loaded.encode(sample, add_eos=True)), sample)
            self.assertEqual(loaded.vocab_size, tokenizer.vocab_size)


if __name__ == "__main__":
    unittest.main()
