import tempfile
import unittest
from pathlib import Path

import torch

from alpha_vip.evaluate import evaluate_records, load_evaluation_records, validate_evaluation_audit
from alpha_vip.model import AlphaLanguageModel, ModelConfig
from alpha_vip.tokenizer import AlphaBPETokenizer


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tokenizer = AlphaBPETokenizer.train_from_text(
            "سلام دنیا\nHello world\nBonjour le monde\n", vocab_size=300, min_frequency=1
        )
        self.model = AlphaLanguageModel(ModelConfig(
            vocab_size=self.tokenizer.vocab_size,
            block_size=16,
            d_model=16,
            n_heads=2,
            n_layers=1,
            dropout=0.0,
        ))

    def test_metrics_are_reported_separately_for_each_language(self):
        records = [
            {"text": "سلام دنیا", "language": "fa", "document_id": "fa-1"},
            {"text": "Hello world", "language": "en", "document_id": "en-1"},
        ]
        result = evaluate_records(self.model, self.tokenizer, records)
        self.assertEqual(set(result["per_language"]), {"en", "fa"})
        self.assertGreater(result["overall"]["tokens"], 0)
        self.assertGreater(result["per_language"]["fa"]["perplexity"], 0)
        self.assertEqual(result["per_language"]["en"]["documents"], 1)

    def test_loader_rejects_non_test_split(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eval.jsonl"
            path.write_text(
                '{"text":"bonjour","language":"fr","document_id":"d1","split":"train"}\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "split='test'"):
                load_evaluation_records(path)

    def test_loader_rejects_document_language_leakage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eval.jsonl"
            path.write_text(
                '{"text":"hello","language":"en","document_id":"same","split":"test"}\n'
                '{"text":"سلام","language":"fa","document_id":"same","split":"test"}\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "multiple languages"):
                load_evaluation_records(path)

    def test_loader_rejects_invalid_language_tag(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eval.jsonl"
            path.write_text(
                '{"text":"hello","language":"not a tag","document_id":"d1","split":"test"}\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "BCP-47-style"):
                load_evaluation_records(path)

    def test_audit_report_is_mandatory_before_evaluation(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "eval.jsonl"
            data.write_text(
                '{"text":"hello","language":"en","document_id":"d1","split":"test"}\\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "audit report is missing"):
                validate_evaluation_audit(data, Path(directory) / "manifest.json")


if __name__ == "__main__":
    unittest.main()
