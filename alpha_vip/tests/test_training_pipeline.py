import json
import tempfile
import unittest
from pathlib import Path
from argparse import Namespace

import torch

from alpha_vip.prepare_corpus import prepare
from alpha_vip.train import train


class TrainingPipelineTests(unittest.TestCase):
    def test_one_step_training_requires_audited_corpus_and_writes_fresh_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "datasets": [
                            {
                                "id": "ci-synthetic",
                                "url": "https://example.test/ci",
                                "license": "CC0-1.0",
                                "version": "fixture-v1",
                                "approval_status": "approved",
                                "license_url": "https://example.test/license",
                                "rights_holder": "Synthetic CI Fixture",
                                "snapshot_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                                "acquired_at": "2026-12-01",
                                "training_use": "allowed",
                                "commercial_use": "allowed",
                                "privacy_review": "passed",
                                "provenance_review": "passed",
                                "reviewer": "ALPHA CI fixture",
                                "reviewed_at": "2026-12-15",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            raw_corpus = root / "raw.jsonl"
            documents = [
                "آلفا هوش مصنوعی مستقل است و آموزش باید مرحله‌ای باشد. " * 80,
                "یادگیری ماشین به داده پاک و ارزیابی درست نیاز دارد. " * 80,
                "مدل زبانی با پیش‌بینی توکن بعدی آموزش می‌بیند. " * 80,
                "آزمون مستقل کیفیت و پایداری سامانه را می‌سنجد. " * 80,
            ]
            with raw_corpus.open("w", encoding="utf-8") as handle:
                for index, text in enumerate(documents):
                    handle.write(
                        json.dumps(
                            {
                                "source_id": "ci-synthetic",
                                "document_id": f"doc-{index}",
                                "text": text,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
            prepared = root / "prepared.jsonl"
            prepare(raw_corpus, manifest, prepared, seed=7101)

            checkpoint = root / "alpha-test.pt"
            args = Namespace(
                data=str(prepared),
                manifest=str(manifest),
                prepared_report=None,
                output=str(checkpoint),
                block_size=16,
                d_model=32,
                n_heads=4,
                n_layers=1,
                dropout=0.0,
                batch_size=2,
                max_steps=1,
                learning_rate=1e-3,
                tokenizer_vocab_size=512,
                tokenizer_min_frequency=1,
                save_every=1,
                resume=None,
                log_every=1,
                seed=7101,
                cpu=True,
            )
            train(args)
            self.assertTrue(checkpoint.is_file())
            tokenizer_path = root / "alpha-test.pt.tokenizer.json"
            self.assertTrue(tokenizer_path.is_file())
            saved = torch.load(checkpoint, map_location="cpu", weights_only=False)
            self.assertEqual(saved["weights_origin"], "random_initialization")
            self.assertEqual(saved["tokenizer"], "alpha-bytelevel-bpe-v1")
            self.assertEqual(saved["tokenizer_file"], tokenizer_path.name)
            self.assertEqual(saved["tokenizer_vocab_size"], saved["config"]["vocab_size"])
            self.assertEqual(saved["steps"], 1)
            self.assertGreater(saved["parameter_count"], 0)
            self.assertGreater(saved["training_documents"], 0)
            self.assertEqual(saved["validation_documents"], 1)
            self.assertEqual(saved["test_documents"], 1)
            self.assertEqual(len(saved["training_data_sha256"]), 64)
            self.assertEqual(len(saved["prepared_report_sha256"]), 64)
            self.assertEqual(len(saved["tokenizer_sha256"]), 64)
            self.assertIsNotNone(saved["validation_loss"])

            self.assertIsNotNone(saved["test_loss"])
            self.assertIn("optimizer_state", saved)
            self.assertTrue(checkpoint.with_name(checkpoint.name + ".tokenizer.json").is_file())

            # Resume the same audited run to a higher total step count.
            args.resume = str(checkpoint)
            args.max_steps = 2
            train(args)
            resumed = torch.load(checkpoint, map_location="cpu", weights_only=False)
            self.assertEqual(resumed["steps"], 2)
            self.assertEqual(resumed["training_data_sha256"], saved["training_data_sha256"])

    def test_training_refuses_unapproved_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"datasets": []}), encoding="utf-8")
            prepared = root / "prepared.jsonl"
            prepared.write_text("{}\n", encoding="utf-8")
            report = root / "prepared.jsonl.report.json"
            report.write_text(
                json.dumps(
                    {
                        "status": "prepared_not_trained",
                        "prepared_output_sha256": "0" * 64,
                        "source_ids": ["unknown"],
                        "source_registry": {"unknown": {}},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "approved datasets"):
                from alpha_vip.train import validate_prepared_corpus
                validate_prepared_corpus(prepared, manifest)


if __name__ == "__main__":
    unittest.main()
