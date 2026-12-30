import tempfile
import unittest
import zipfile
from pathlib import Path

from alpha_lm.extract_training_bundle import extract_bundle


class TrainingBundleExtractionTests(unittest.TestCase):
    def make_archive(self, root, entries):
        archive = root / "bundle.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for name, value in entries:
                bundle.writestr(name, value)
        return archive

    def test_extracts_manifest_and_relative_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = self.make_archive(root, [
                ("manifest.json", '{"sources": []}'),
                ("sources/train.txt", "approved text"),
            ])
            destination = root / "out"
            manifest = extract_bundle(archive, destination)
            self.assertTrue(manifest.is_file())
            self.assertEqual(
                (destination / "sources" / "train.txt").read_text(encoding="utf-8"),
                "approved text",
            )

    def test_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = self.make_archive(root, [
                ("manifest.json", "{}"),
                ("../escape.txt", "outside"),
            ])
            with self.assertRaisesRegex(ValueError, "unsafe archive path"):
                extract_bundle(archive, root / "out")
            self.assertFalse((root / "escape.txt").exists())

    def test_rejects_oversized_uncompressed_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = self.make_archive(root, [
                ("manifest.json", "{}"),
                ("sources/train.txt", "0123456789"),
            ])
            with self.assertRaisesRegex(ValueError, "exceeds the configured"):
                extract_bundle(archive, root / "out", max_uncompressed_bytes=5)

    def test_requires_manifest_at_archive_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = self.make_archive(root, [("nested/manifest.json", "{}")])
            with self.assertRaisesRegex(ValueError, "manifest.json at its root"):
                extract_bundle(archive, root / "out")

    def test_rejects_windows_path_separators(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = self.make_archive(root, [
                ("manifest.json", "{}"),
                ("..\\escape.txt", "outside"),
            ])
            with self.assertRaisesRegex(ValueError, "POSIX separators"):
                extract_bundle(archive, root / "out")


if __name__ == "__main__":
    unittest.main()
