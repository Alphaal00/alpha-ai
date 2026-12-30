import unittest

from alpha_lm.tokenizer import BOS_ID, EOS_ID, VOCAB_SIZE, decode, encode


class TokenizerTests(unittest.TestCase):
    def test_round_trip_persian_utf8(self):
        value = "سلام آلفا"
        self.assertEqual(decode(encode(value)), value)

    def test_special_tokens_and_byte_vocabulary(self):
        self.assertEqual(VOCAB_SIZE, 258)
        self.assertEqual(encode("A"), [BOS_ID, 65, EOS_ID])


try:
    import torch
    from alpha_lm.model import ALPHALM, ModelConfig
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False


@unittest.skipUnless(HAS_TORCH, "PyTorch is required for model smoke tests")
class TransformerTests(unittest.TestCase):
    def test_forward_and_next_token_loss(self):
        config = ModelConfig(
            context_length=16, d_model=32, n_heads=4, n_layers=2, dropout=0.0
        )
        model = ALPHALM(config)
        tokens = torch.randint(0, VOCAB_SIZE, (2, 12))
        logits, loss = model(tokens, tokens)
        self.assertEqual(tuple(logits.shape), (2, 12, VOCAB_SIZE))
        self.assertTrue(torch.isfinite(loss).item())
        self.assertGreater(model.parameter_count(), 0)

    def test_rejects_context_overflow(self):
        model = ALPHALM(ModelConfig(
            context_length=8, d_model=16, n_heads=2, n_layers=1
        ))
        tokens = torch.zeros((1, 9), dtype=torch.long)
        with self.assertRaises(ValueError):
            model(tokens)


if __name__ == "__main__":
    unittest.main()
