import json
import tempfile
import unittest
from pathlib import Path

from alpha_vip.prepare_corpus import prepare


class CorpusPreparationTests(unittest.TestCase):
    def test_normalizes_filters_deduplicates_and_splits_by_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "datasets": [
                            {
                                "id": "licensed-source",
                                "url": "https://example.org/data",
                                "license": "CC0-1.0",
                                "version": "1.0",
                                "approval_status": "approved",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            source = root / "raw.jsonl"
            with source.open("w", encoding="utf-8") as handle:
                for index in range(20):
                    record = {
                        "source_id": "licensed-source",
                        "document_id": f"document-{index}",
                        "text": "اين متن شامل كلمه ي و فاصله  است.",
                    }
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                    handle.write(
                        json.dumps(
                            {
                                "source_id": "licensed-source",
                                "document_id": f"document-{index}",
                                "text": f"ادامه سند شماره {index} با محتوای مستقل و معتبر.",
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                handle.write(
                    json.dumps(
                        {
                            "source_id": "licensed-source",
                            "document_id": "private-doc",
                            "text": "این سند دارای ایمیل test@example.org است.",
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )

            output = root / "prepared.jsonl"
            report = prepare(source, manifest, output, seed=13)
            records = [
                json.loads(line)
                for line in output.read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual(report["status"], "prepared_not_trained")
            self.assertEqual(report["rejected_records"]["email"], 1)
            self.assertEqual(report["rejected_records"]["exact_duplicate"], 19)
            self.assertEqual(len(records), 21)
            self.assertTrue(all("test@example.org" not in row["text"] for row in records))
            self.assertTrue(all("کلمه ی" in row["text"] for row in records if row["text"].startswith("این")))
            assignments = {}
            for row in records:
                previous = assignments.setdefault(row["document_id"], row["split"])
                self.assertEqual(previous, row["split"])
            self.assertEqual({row["split"] for row in records}, {"train", "validation", "test"})
            self.assertTrue(output.with_suffix(".jsonl.report.json").is_file())

    def test_rejects_source_not_in_approved_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "datasets": [
                            {
                                "id": "approved",
                                "url": "https://example.org",
                                "license": "CC0-1.0",
                                "version": "1",
                                "approval_status": "approved",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            source = root / "raw.jsonl"
            source.write_text(
                json.dumps(
                    {
                        "source_id": "unreviewed",
                        "document_id": "doc-1",
                        "text": "متن آزمایشی",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "not approved"):
                prepare(source, manifest, root / "out.jsonl")


if __name__ == "__main__":
    unittest.main()
