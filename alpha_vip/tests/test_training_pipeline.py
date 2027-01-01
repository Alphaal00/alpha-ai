import json
import tempfile
import unittest
from pathlib import Path
from argparse import Namespace

import torch

from alpha_vip.train import train


class TrainingPipelineTests(unittest.TestCase):
    def test_one_step_training_writes_fresh_checkpoint_with_document_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "tiny.jsonl"
            documents = [
                "آلفا هوش مصنوعی مستقل است و آموزش باید مرحله‌ای باشد. " * 80,
                "یادگیری ماشین به داده پاک و ارزیابی درست نیاز دارد. " * 80,
                "مدل زبانی با پیش‌بینی توکن بعدی آموزش می‌بیند. " * 80,
                "آزمون مستقل کیفیت و پایداری سامانه را می‌سنجد. " * 80,
            ]
            with corpus.open("w", encoding="utf-8") as handle:
                for index, text in enumerate(documents):
                    handle.write(
                        json.dumps(
                            {"document_id": f"doc-{index}", "text": text},
                            ensure_ascii=False,
                        )
                        + "\n"
                    )

            checkpoint = root / "alpha-test.pt"
            args = Namespace(
                data=str(corpus),
                output=str(checkpoint),
                block_size=16,
                d_model=32,
                n_heads=4,
                n_layers=1,
                dropout=0.0,
                batch_size=2,
                max_steps=1,
                learning_rate=1e-3,
                log_every=1,
                seed=7101,
                validation_fraction=0.25,
                cpu=True,
            )
            train(args)
            self.assertTrue(checkpoint.is_file())
            saved = torch.load(checkpoint, map_location="cpu", weights_only=False)
            self.assertEqual(saved["weights_origin"], "random_initialization")
            self.assertEqual(saved["steps"], 1)
            self.assertGreater(saved["parameter_count"], 0)
            self.assertEqual(saved["training_documents"], 3)
            self.assertEqual(saved["validation_documents"], 1)
            self.assertEqual(len(saved["training_data_sha256"]), 64)
            self.assertIsNotNone(saved["validation_loss"])


if __name__ == "__main__":
    unittest.main()
