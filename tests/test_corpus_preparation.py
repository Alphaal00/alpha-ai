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
            "language": language,
            "license": "CC0-1.0",
            "attribution": "Public domain test fixture",
            "rights_review_status": "approved",
            "rights_evidence_url": "https://example.test/license",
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
                    "language": "fa",
                    "license": "CC0-1.0",
                    "attribution": "test",
                    "rights_review_status": "approved",
                    "rights_evidence_url": "https://example.test/license",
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
