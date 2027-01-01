import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from alpha_lm.prepare_corpus import prepare


class CorpusPreparationTests(unittest.TestCase):
    def _source(self, root, name, split, text, language="fa"):
        path = root / name
        path.write_text(text, encoding="utf-8")
        return {
            "path": name,
            "source_url": f"https://example.test/{name}",
            "source_version": "fixture-v1",
            "language": language,
            "license": "CC0-1.0",
            "attribution": "Public domain test fixture",
            "rights_review_status": "approved",
            "rights_evidence_url": "https://example.test/license",
            "model_training_permission": "allowed",
            "commercial_use_permission": "allowed",
            "corpus_redistribution_permission": "allowed",
            "weight_distribution_review_status": "approved",
            "privacy_review_status": "passed",
            "reviewer": "test-reviewer",
            "reviewed_at": "2026-12-30",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "split": split,
        }

    def test_builds_source_disjoint_splits_and_language_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = {
                "sources": [
                    self._source(root, "train.txt", "train", "الف " * 80, "fa"),
                    self._source(root, "validation.txt", "validation", "English " * 80, "en"),
                    self._source(root, "test.txt", "test", "ج " * 80, "fa"),
                ]
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            output = root / "out"
            report = prepare(manifest_path, output)
            self.assertEqual(set(report["outputs"]), {"train", "validation", "test"})
            self.assertTrue((output / "corpus-audit.json").is_file())
            self.assertIn("الف", (output / "train.txt").read_text(encoding="utf-8"))
            self.assertNotIn("ب", (output / "train.txt").read_text(encoding="utf-8"))
            self.assertEqual([item["language"] for item in report["sources"]], ["fa", "en", "fa"])

    def test_rejects_invalid_language_tag(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120, "Persian"),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid language tag"):
                prepare(manifest_path, root / "out")

    def test_rejects_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[0]["sha256"] = "0" * 64
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                prepare(manifest_path, root / "out")

    def test_rejects_manifest_path_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            outside = root.parent / (root.name + "-outside.txt")
            outside.write_text("x" * 120, encoding="utf-8")
            try:
                entry = {
                    "path": "../" + outside.name,
                    "source_url": "https://example.test/outside",
                    "source_version": "fixture-v1",
                    "language": "fa",
                    "license": "CC0-1.0",
                    "attribution": "test",
                    "rights_review_status": "approved",
                    "rights_evidence_url": "https://example.test/license",
                    "model_training_permission": "allowed",
                    "commercial_use_permission": "allowed",
                    "corpus_redistribution_permission": "allowed",
                    "weight_distribution_review_status": "approved",
                    "privacy_review_status": "passed",
                    "reviewer": "test-reviewer",
                    "reviewed_at": "2026-12-30",
                    "sha256": hashlib.sha256(outside.read_bytes()).hexdigest(),
                    "split": "train",
                }
                entries = [
                    entry,
                    self._source(root, "validation.txt", "validation", "ب" * 120),
                    self._source(root, "test.txt", "test", "ج" * 120),
                ]
                manifest_path = root / "manifest.json"
                manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "escapes"):
                    prepare(manifest_path, root / "out")
            finally:
                outside.unlink(missing_ok=True)

    def test_rejects_unapproved_license(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[1]["license"] = "CC-BY-SA-4.0"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not allowlisted"):
                prepare(manifest_path, root / "out")

    def test_rejects_source_without_explicit_rights_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[0]["rights_review_status"] = "pending"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "rights review is not approved"):
                prepare(manifest_path, root / "out")

    def test_rejects_source_without_model_training_permission(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[0]["model_training_permission"] = "pending"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "model-training permission"):
                prepare(manifest_path, root / "out")

    def test_rejects_source_without_commercial_use_permission(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[1]["commercial_use_permission"] = "not-approved"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "commercial-use permission"):
                prepare(manifest_path, root / "out")

    def test_rejects_corpus_without_redistribution_permission(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[0]["corpus_redistribution_permission"] = "not-allowed"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "corpus redistribution permission"):
                prepare(manifest_path, root / "out")

    def test_rejects_unreviewed_model_weight_distribution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[2]["weight_distribution_review_status"] = "pending"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "weight distribution review"):
                prepare(manifest_path, root / "out")

    def test_rejects_placeholder_source_version(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[0]["source_version"] = "REPLACE_WITH_RELEASE"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source_version is still a placeholder"):
                prepare(manifest_path, root / "out")

    def test_rejects_non_https_source_url(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[0]["source_url"] = "http://example.test/source"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source URL must use HTTPS"):
                prepare(manifest_path, root / "out")

    def test_rejects_placeholder_review_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[0]["reviewer"] = "PENDING_REVIEW"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "reviewer is still pending"):
                prepare(manifest_path, root / "out")

    def test_rejects_source_without_privacy_review(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [
                self._source(root, "a.txt", "train", "a" * 120),
                self._source(root, "b.txt", "validation", "b" * 120),
                self._source(root, "c.txt", "test", "c" * 120),
            ]
            entries[1]["privacy_review_status"] = "pending"
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({"sources": entries}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "privacy review has not passed"):
                prepare(manifest_path, root / "out")


if __name__ == "__main__":
    unittest.main()
