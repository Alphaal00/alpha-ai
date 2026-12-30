import tempfile
import unittest
from pathlib import Path
import numpy as np
from alpha_transformer import AlphaTransformer


class TransformerTests(unittest.TestCase):
    def setUp(self):
        self.model = AlphaTransformer(vocab_size=32, context_size=8, d_model=12, d_ff=20, seed=3)

    def test_forward_and_loss(self):
        x = np.array([[1, 2, 3, 4], [4, 3, 2, 1]])
        y = np.array([[2, 3, 4, 5], [3, 2, 1, 0]])
        logits, _ = self.model._forward(x)
        self.assertEqual(logits.shape, (2, 4, 32))
        self.assertTrue(np.isfinite(self.model.loss(x, y)))

    def test_training_updates_weights_and_loss_is_finite(self):
        x = np.array([[1, 2, 3, 4], [1, 2, 3, 4]])
        y = np.array([[2, 3, 4, 5], [2, 3, 4, 5]])
        before = self.model.p["head"].copy()
        loss = self.model.train_step(x, y, learning_rate=0.02)
        self.assertTrue(np.isfinite(loss))
        self.assertFalse(np.array_equal(before, self.model.p["head"]))

    def test_causal_mask_blocks_future_tokens(self):
        x = np.array([[1, 2, 3, 4]])
        logits_a, _ = self.model._forward(x)
        changed = x.copy()
        changed[0, 3] = 9
        logits_b, _ = self.model._forward(changed)
        np.testing.assert_allclose(logits_a[0, :3], logits_b[0, :3], atol=1e-10)

    def test_save_load_and_generate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "model.json"
            self.model.save(path)
            restored = AlphaTransformer.load(path)
            self.assertEqual(restored.vocab_size, self.model.vocab_size)
            generated = restored.generate([1, 2], max_new_tokens=3)
            self.assertEqual(len(generated), 5)


if __name__ == "__main__":
    unittest.main()
