import json
import tempfile
import unittest
from pathlib import Path

from alpha_vip.prepare_corpus import prepare, approved_sources, normalize_text


class CorpusPreparationTests(unittest.TestCase):
    def _fixture(self, root, documents):
        manifest = root / "manifest.json"
        manifest.write_text(
            json.dumps({
                "schema_version": 1,
                "datasets": [{
                    "id": "approved-fixture",
                    "url": "https://example.test/dataset",
                    "license": "CC0-1.0",
                    "version": "fixture-v1",
                    "approval_status": "approved",
                }],
            }),
            encoding="utf-8",
        )
        raw = root / "raw.jsonl"
        with raw.open("w", encoding="utf-8") as handle:
            for document_id, text in documents:
                handle.write(json.dumps({
                    "source_id": "approved-fixture",
                    "document_id": document_id,
                    "text": text,
                }, ensure_ascii=False) + "\n")
        return manifest, raw

    def test_persian_normalization(self):
        self.assertEqual(normalize_text("  كتاب\nمي‌رود  "), "کتاب می‌رود")

    def test_preparation_filters_pii_and_exact_duplicates_and_splits_by_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = [
                (f"doc-{i}", f"متن آموزشی مستقل شماره {i} درباره یادگیری زبان و دانش.")
                for i in range(12)
            ]
            docs += [
                ("pii-email", "برای تماس test@example.com پیام بدهید."),
                ("pii-phone", "شماره تماس 09123456789 است."),
                ("pii-url", "منبع در https://example.test/private قرار دارد."),
                ("duplicate", "متن آموزشی مستقل شماره 0 درباره یادگیری زبان و دانش."),
            ]
            manifest, raw = self._fixture(root, docs)
            output = root / "prepared.jsonl"
            report = prepare(raw, manifest, output, seed=7101)

            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(report["records_written"], 12)
            self.assertEqual(report["rejected_records"]["email"], 1)
            self.assertEqual(report["rejected_records"]["phone_or_long_number"], 1)
            self.assertEqual(report["rejected_records"]["url"], 1)
            self.assertEqual(report["rejected_records"]["exact_duplicate"], 1)
            self.assertEqual(len({row["document_id"] for row in rows}), 12)

            split_by_document = {}
            for row in rows:
                previous = split_by_document.setdefault(row["document_id"], row["split"])
                self.assertEqual(previous, row["split"])
                self.assertNotRegex(row["text"], r"test@example\\.com|09123456789|https://")

            self.assertEqual(set(split_by_document.values()), {"train", "validation", "test"})
            report_path = output.with_suffix(output.suffix + ".report.json")
            saved_report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(saved_report["prepared_output_sha256"], report["prepared_output_sha256"])
            self.assertEqual(saved_report["status"], "prepared_not_trained")

    def test_manifest_without_approved_sources_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps({"datasets": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no approved datasets"):
                approved_sources(manifest)


if __name__ == "__main__":
    unittest.main()
