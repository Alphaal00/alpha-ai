import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from alpha_lm.tokenizer import AlphaBPETokenizer, BOS_ID, EOS_ID, VOCAB_SIZE, decode, encode
from alpha_lm.train import resolve_device, verify_audit


class GPUSelectionTests(unittest.TestCase):
    def test_cpu_is_rejected_when_cuda_is_required(self):
        with patch("alpha_lm.train.torch.cuda.is_available", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "refusing to fall back to CPU"):
                resolve_device(require_cuda=True)

    def test_cpu_remains_available_for_explicit_development_runs(self):
        with patch("alpha_lm.train.torch.cuda.is_available", return_value=False):
            self.assertEqual(str(resolve_device()), "cpu")

    def test_cuda_device_is_selected_when_available(self):
        with patch("alpha_lm.train.torch.cuda.is_available", return_value=True):
            self.assertEqual(str(resolve_device(require_cuda=True)), "cuda")


class TokenizerTests(unittest.TestCase):
    def test_round_trip_persian_utf8(self):
        value = "سلام آلفا"
        self.assertEqual(decode(encode(value)), value)

    def test_special_tokens_and_byte_vocabulary(self):
        self.assertEqual(VOCAB_SIZE, 258)
        self.assertEqual(encode("A"), [BOS_ID, 65, EOS_ID])

    def test_bpe_round_trip_for_persian_and_unknown_text(self):
        tokenizer = AlphaBPETokenizer.train(
            ["سلام آلفا. سلام جهان. آلفا هوش مصنوعی."],
            vocab_size=300, min_frequency=2,
        )
        sample = "سلام آلفا و متن تازه"
        ids = tokenizer.encode(sample)
        self.assertEqual(tokenizer.decode(ids), sample)
        self.assertLessEqual(max(ids), tokenizer.vocab_size - 1)

    def test_bpe_serialization_round_trip(self):
        tokenizer = AlphaBPETokenizer.train(["سلام سلام"], vocab_size=280)
        restored = AlphaBPETokenizer.from_dict(tokenizer.to_dict())
        self.assertEqual(restored.decode(restored.encode("سلام")), "سلام")

    def test_bpe_round_trip_across_scripts_and_emoji(self):
        training = "سلام مرحبا नमस्ते 你好 hello Привет 🌍"
        tokenizer = AlphaBPETokenizer.train([training], vocab_size=420)
        sample = "سلام مرحبا नमस्ते 你好 hello Привет 🌍 unseen 🧠"
        self.assertEqual(tokenizer.decode(tokenizer.encode(sample)), sample)

    def test_training_requires_hashes_matching_audited_three_way_split(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = {}
            outputs = {}
            for split in ("train", "validation", "test"):
                path = root / f"{split}.txt"
                path.write_text(split * 100, encoding="utf-8")
                paths[split] = path
                outputs[split] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            audit = root / "corpus-audit.json"
            audit.write_text(json.dumps({
                "format": "alpha-corpus-audit-v1", "outputs": outputs
            }), encoding="utf-8")
            hashes = verify_audit(
                audit, paths["train"], paths["validation"], paths["test"]
            )
            self.assertIn("audit_sha256", hashes)
            self.assertIn("test_sha256", hashes)

    def test_training_rejects_modified_split_after_audit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = {}
            outputs = {}
            for split in ("train", "validation", "test"):
                path = root / f"{split}.txt"
                path.write_text(split * 100, encoding="utf-8")
                paths[split] = path
                outputs[split] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            audit = root / "corpus-audit.json"
            audit.write_text(json.dumps({
                "format": "alpha-corpus-audit-v1", "outputs": outputs
            }), encoding="utf-8")
            paths["test"].write_text("tampered", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "test corpus hash"):
                verify_audit(
                    audit, paths["train"], paths["validation"], paths["test"]
                )


try:
    import torch
    from alpha_lm.model import ALPHALM, ModelConfig
    from alpha_lm.inference import generate_text, load_model
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False


@unittest.skipUnless(HAS_TORCH, "PyTorch is required for model smoke tests")
class TransformerTests(unittest.TestCase):
    def make_model(self):
        return ALPHALM(ModelConfig(
            context_length=16, d_model=32, n_heads=4, n_kv_heads=2, n_layers=2, dropout=0.0
        ))

    def test_forward_and_next_token_loss(self):
        model = self.make_model()
        tokens = torch.randint(0, VOCAB_SIZE, (2, 12))
        logits, loss = model(tokens, tokens)
        self.assertEqual(tuple(logits.shape), (2, 12, VOCAB_SIZE))
        self.assertTrue(torch.isfinite(loss).item())
        self.assertGreater(model.parameter_count(), 0)

    def test_rejects_context_overflow(self):
        model = ALPHALM(ModelConfig(
            context_length=8, d_model=16, n_heads=2, n_kv_heads=1, n_layers=1
        ))
        tokens = torch.zeros((1, 9), dtype=torch.long)
        with self.assertRaises(ValueError):
            model(tokens)

    def test_causal_attention_hides_future_tokens(self):
        model = self.make_model().eval()
        first = torch.tensor([[BOS_ID, 10, 11, 12, 13, 14]])
        changed_future = torch.tensor([[BOS_ID, 10, 11, 99, 98, 97]])
        with torch.no_grad():
            first_logits, _ = model(first)
            changed_logits, _ = model(changed_future)
        torch.testing.assert_close(first_logits[:, :3], changed_logits[:, :3])

    def test_generation_returns_prompt_and_new_tokens(self):
        model = self.make_model().eval()
        prompt = torch.tensor([[BOS_ID, 65]])
        result = model.generate(prompt, max_new_tokens=3, temperature=1.0, top_k=5)
        self.assertEqual(tuple(result.shape), (1, 5))
        self.assertEqual(result[0, :2].tolist(), [BOS_ID, 65])

    def test_checkpoint_round_trip_and_text_generation(self):
        model = self.make_model()
        payload = {
            "format": "alpha-lm-v2",
            "config": model.config_dict(),
            "state_dict": model.state_dict(),
            "training": {"initialization": "random", "pretrained_weights": False},
        }
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "alpha-test.pt"
            torch.save(payload, checkpoint)
            restored = load_model(checkpoint, device="cpu")
            self.assertFalse(restored.training)
            generated = generate_text(restored, "سلام", max_new_tokens=2, top_k=5)
            self.assertTrue(generated.startswith("سلام"))

    def test_inference_rejects_empty_prompt(self):
        model = self.make_model().eval()
        with self.assertRaises(ValueError):
            generate_text(model, "  ", max_new_tokens=1)

    def test_incremental_kv_cache_matches_full_causal_forward(self):
        model = self.make_model().eval()
        tokens = torch.randint(0, VOCAB_SIZE, (2, 12))
        with torch.no_grad():
            full_logits, _ = model(tokens)
            prefix_logits, _, cache = model(tokens[:, :-1], use_cache=True)
            next_logits, _, next_cache = model(
                tokens[:, -1:], past_key_values=cache, use_cache=True
            )
        torch.testing.assert_close(next_logits[:, -1], full_logits[:, -1], rtol=1e-4, atol=1e-5)
        self.assertEqual(len(next_cache), len(model.blocks))
        self.assertEqual(next_cache[0][0].size(-2), tokens.size(1))

    def test_cached_decode_rejects_multiple_new_tokens(self):
        model = self.make_model().eval()
        tokens = torch.randint(0, VOCAB_SIZE, (1, 5))
        with torch.no_grad():
            _, _, cache = model(tokens, use_cache=True)
            with self.assertRaises(ValueError):
                model(tokens[:, :2], past_key_values=cache, use_cache=True)

    def test_generation_with_kv_cache_crosses_context_window(self):
        model = ALPHALM(ModelConfig(
            context_length=8, d_model=16, n_heads=2, n_kv_heads=1, n_layers=1
        )).eval()
        prompt = torch.tensor([[BOS_ID, 65, 66, 67, 68, 69, 70, 71]])
        result = model.generate(prompt, max_new_tokens=4, temperature=1.0, top_k=5)
        self.assertGreaterEqual(result.size(1), 9)
        self.assertLessEqual(result.size(1), 12)
        self.assertEqual(result[0, :8].tolist(), prompt[0].tolist())


@unittest.skipUnless(HAS_TORCH, "PyTorch is required for held-out evaluation tests")
class HeldOutEvaluationTests(unittest.TestCase):
    def test_audited_test_split_evaluation_reports_metrics_without_training(self):
        import hashlib
        from alpha_lm.evaluate_corpus import evaluate_test_corpus

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            test_path = root / "test.txt"
            test_text = ("سلام آلفا hello world. " * 80)
            test_path.write_text(test_text, encoding="utf-8")
            tokenizer = AlphaBPETokenizer.train([test_text], vocab_size=300)
            model = ALPHALM(ModelConfig(
                vocab_size=tokenizer.vocab_size, context_length=16,
                d_model=32, n_heads=4, n_kv_heads=2, n_layers=1,
            ))
            checkpoint = root / "model.pt"
            torch.save({
                "format": "alpha-lm-v2",
                "config": model.config_dict(),
                "state_dict": model.state_dict(),
                "tokenizer": tokenizer.to_dict(),
                "training": {"steps": 1, "test_split_used_for_training": False},
            }, checkpoint)
            audit_path = root / "corpus-audit.json"
            audit_path.write_text(json.dumps({
                "format": "alpha-corpus-audit-v1",
                "outputs": {"test": {
                    "sha256": hashlib.sha256(test_path.read_bytes()).hexdigest()
                }},
                "sources": [{"split": "test", "language": "fa"}],
            }), encoding="utf-8")
            report_path = root / "evaluation.json"
            report = evaluate_test_corpus(
                checkpoint, test_path, audit_path,
                output_path=report_path, device="cpu"
            )
            self.assertTrue(report_path.read_bytes().endswith(b"\n"))
            self.assertEqual(json.loads(report_path.read_text(encoding="utf-8"))["format"],
                             "alpha-lm-test-evaluation-v1")
            self.assertEqual(report["evaluation_split"], "test")
            self.assertFalse(report["gradient_updates_performed"])
            self.assertGreater(report["test_tokens"], 0)
            self.assertTrue(torch.isfinite(torch.tensor(report["next_token_loss"])).item())
            self.assertEqual(report["test_source_languages"], ["fa"])

    def test_held_out_evaluation_rejects_modified_test_corpus(self):
        import hashlib
        from alpha_lm.evaluate_corpus import evaluate_test_corpus

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            test_path = root / "test.txt"
            test_path.write_text("original held out text", encoding="utf-8")
            audit_path = root / "corpus-audit.json"
            audit_path.write_text(json.dumps({
                "format": "alpha-corpus-audit-v1",
                "outputs": {"test": {
                    "sha256": hashlib.sha256(test_path.read_bytes()).hexdigest()
                }},
            }), encoding="utf-8")
            test_path.write_text("modified held out text", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "test corpus hash"):
                evaluate_test_corpus(
                    root / "missing-checkpoint.pt", test_path, audit_path,
                    device="cpu",
                )


class DistillationLeakageTests(unittest.TestCase):
    def test_tokenizer_is_fitted_only_on_training_rows(self):
        from alpha_lm.distill_train import train_tokenizer

        training_rows = [
            {"prompt": "train prompt", "response": "train response"},
        ]
        validation_rows = [
            {"prompt": "validation-only prompt", "response": "validation-only response"},
        ]
        with patch("alpha_lm.distill_train.AlphaBPETokenizer.train") as train:
            train_tokenizer(training_rows, vocab_size=512)
        supplied_texts = train.call_args.args[0]
        self.assertEqual(supplied_texts, ["train prompt\ntrain response"])
        self.assertNotIn(
            validation_rows[0]["prompt"] + "\n" + validation_rows[0]["response"],
            supplied_texts,
        )


if __name__ == "__main__":
    unittest.main()
