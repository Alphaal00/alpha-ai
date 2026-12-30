import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("prepare_corpus.py")


class CorpusPipelineTests(unittest.TestCase):
    def run_pipeline(self, root, manifest):
        manifest_path = root / "manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        output = root / "out" / "corpus.txt"
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--manifest", str(manifest_path), "--out", str(output)],
            text=True, capture_output=True
        )
        return result, output

    def entry(self, path, text, license_id="CC-BY-4.0"):
        source = path.parent / path.name
        source.write_text(text, encoding="utf-8")
        return {
            "path": path.name,
            "source_url": "https://example.org/source",
            "license": license_id,
            "attribution": "Example author; example title",
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        }

    def test_accepts_verified_cc_by_and_writes_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.txt"
            text = "متن آموزشی مجاز " * 20
            source.write_text(text, encoding="utf-8")
            entry = {
                "path": "source.txt", "source_url": "https://example.org/source",
                "license": "CC-BY-4.0", "attribution": "Author and title",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest()
            }
            result, output = self.run_pipeline(root, {"sources": [entry]})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(output.exists())
            self.assertTrue(output.with_suffix(".txt.audit.json").exists())

    def test_rejects_noncommercial_license(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.txt"
            source.write_text("متن " * 100, encoding="utf-8")
            entry = {
                "path": "source.txt", "source_url": "https://example.org/source",
                "license": "CC-BY-NC-ND-4.0", "attribution": "Author",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest()
            }
            result, _ = self.run_pipeline(root, {"sources": [entry]})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("not allowed", result.stderr)

    def test_rejects_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.txt"
            source.write_text("متن " * 100, encoding="utf-8")
            entry = {
                "path": "source.txt", "source_url": "https://example.org/source",
                "license": "CC0-1.0", "attribution": "Author",
                "sha256": "0" * 64
            }
            result, _ = self.run_pipeline(root, {"sources": [entry]})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("SHA-256 mismatch", result.stderr)


if __name__ == "__main__":
    unittest.main()
