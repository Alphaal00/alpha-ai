import json
import tempfile
import unittest
from pathlib import Path
from argparse import Namespace
from alpha_vip.train import train

class TrainingPipelineTests(unittest.TestCase):
    def test_one_step_training_writes_fresh_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "tiny.jsonl"
            # Synthetic fixture is only a software test, not product training data.
            corpus.write_text(json.dumps({"text": ("آلفا هوش مصنوعی مستقل است. " * 80)}, ensure_ascii=False) + "\n", encoding="utf-8")
            checkpoint = root / "alpha-test.pt"
            args = Namespace(data=str(corpus), output=str(checkpoint), block_size=16,
                             d_model=32, n_heads=4, n_layers=1, dropout=0.0,
                             batch_size=2, max_steps=1, learning_rate=1e-3,
                             log_every=1, seed=7101, cpu=True)
            train(args)
            self.assertTrue(checkpoint.is_file())
            import torch
            saved = torch.load(checkpoint, map_location="cpu", weights_only=False)
            self.assertEqual(saved["weights_origin"], "random_initialization")
            self.assertEqual(saved["steps"], 1)
            self.assertGreater(saved["parameter_count"], 0)

if __name__ == "__main__":
    unittest.main()
