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


    def test_generate_supports_top_k_top_p_and_temperature(self):
        prompt = torch.tensor([[self.config.vocab_size - 1, 1]], dtype=torch.long)
        generated = self.model.generate(
            prompt.clone(), max_new_tokens=4, temperature=0.8, top_k=5, top_p=0.9
        )
        self.assertEqual(tuple(generated.shape), (1, 6))

    def test_generate_stops_on_eos(self):
        eos_id = 7
        prompt = torch.tensor([[1, 2]], dtype=torch.long)

        def force_eos(input_ids):
            logits = torch.full(
                (input_ids.size(0), input_ids.size(1), self.config.vocab_size),
                -100.0,
                device=input_ids.device,
            )
            logits[..., eos_id] = 100.0
            return logits, None

        from unittest.mock import patch
        with patch.object(self.model, "forward", side_effect=force_eos):
            generated = self.model.generate(
                prompt, max_new_tokens=10, top_k=1, eos_id=eos_id
            )
        self.assertEqual(tuple(generated.shape), (1, 3))
        self.assertEqual(generated[0, -1].item(), eos_id)

    def test_generate_rejects_invalid_sampling_options(self):
        prompt = torch.tensor([[1]], dtype=torch.long)
        with self.assertRaisesRegex(ValueError, "temperature"):
            self.model.generate(prompt, temperature=0)
        with self.assertRaisesRegex(ValueError, "top_k"):
            self.model.generate(prompt, top_k=0)
        with self.assertRaisesRegex(ValueError, "top_p"):
            self.model.generate(prompt, top_p=1.1)
        with self.assertRaisesRegex(ValueError, "eos_id"):
            self.model.generate(prompt, eos_id=self.config.vocab_size)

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
