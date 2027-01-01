import unittest

import torch

from alpha_vip.model import AlphaLanguageModel, ModelConfig


class AlphaModelInvariantTests(unittest.TestCase):
    def make_model(self):
        config = ModelConfig(
            vocab_size=64,
            block_size=12,
            d_model=32,
            n_heads=4,
            n_layers=2,
            dropout=0.0,
        )
        model = AlphaLanguageModel(config)
        model.eval()
        return model

    def test_future_tokens_cannot_change_past_logits(self):
        torch.manual_seed(11)
        model = self.make_model()
        first = torch.tensor([[1, 2, 3, 4, 5, 6]])
        changed_future = torch.tensor([[1, 2, 3, 40, 41, 42]])
        with torch.no_grad():
            logits_a, _ = model(first)
            logits_b, _ = model(changed_future)
        torch.testing.assert_close(logits_a[:, :3, :], logits_b[:, :3, :])

    def test_token_embedding_and_output_head_are_tied(self):
        model = self.make_model()
        self.assertIs(model.token_embedding.weight, model.lm_head.weight)

    def test_generation_preserves_prefix_and_adds_requested_tokens(self):
        torch.manual_seed(13)
        model = self.make_model()
        prefix = torch.tensor([[1, 2, 3]])
        result = model.generate(prefix.clone(), max_new_tokens=4)
        self.assertEqual(tuple(result.shape), (1, 7))
        self.assertTrue(torch.equal(result[:, :3], prefix))
        self.assertTrue(torch.all((result >= 0) & (result < model.config.vocab_size)).item())

    def test_invalid_head_dimension_is_rejected(self):
        config = ModelConfig(vocab_size=32, block_size=8, d_model=30, n_heads=4, n_layers=1)
        with self.assertRaises(ValueError):
            AlphaLanguageModel(config)


if __name__ == "__main__":
    unittest.main()
