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
                                "license_url": "https://example.org/license",
                                "rights_holder": "Example Dataset Authors",
                                "snapshot_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                                "acquired_at": "2026-12-01",
                                "training_use": "allowed",
                                "commercial_use": "allowed",
                                "privacy_review": "passed",
                                "provenance_review": "passed",
                                "reviewer": "ALPHA data review",
                                "reviewed_at": "2026-12-15",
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
            self.assertEqual(report["source_registry"]["licensed-source"]["license"], "CC0-1.0")

    def test_preserves_per_record_attribution_for_attributed_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "datasets": [
                            {
                                "id": "attributed-source",
                                "url": "https://example.org",
                                "license": "CC-BY-2.0-FR",
                                "version": "2026-07-08",
                                "approval_status": "approved",
                                "license_url": "https://example.org/license",
                                "rights_holder": "Example Dataset Authors",
                                "snapshot_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                                "acquired_at": "2026-12-01",
                                "training_use": "allowed",
                                "commercial_use": "allowed",
                                "privacy_review": "passed",
                                "provenance_review": "passed",
                                "reviewer": "ALPHA data review",
                                "reviewed_at": "2026-12-15",
                                "attribution_required": True,
                                "allowed_record_licenses": ["CC-BY-2.0-FR", "CC0-1.0"],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            raw = root / "raw.jsonl"
            with raw.open("w", encoding="utf-8") as handle:
                for index in range(4):
                    handle.write(
                        json.dumps(
                            {
                                "source_id": "attributed-source",
                                "document_id": f"doc-{index}",
                                "source_record_id": f"sentence-{index}",
                                "author": f"contributor-{index}",
                                "source_url": f"https://example.org/sentence/{index}",
                                "license": "CC-BY-2.0-FR",
                                "text": f"جمله فارسی مستقل شماره {index} برای آزمون انتساب.",
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
            output = root / "prepared.jsonl"
            prepare(raw, manifest, output)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertTrue(all(row["attribution"]["author"].startswith("contributor-") for row in rows))
            self.assertTrue(all(row["attribution"]["license"] == "CC-BY-2.0-FR" for row in rows))

    def test_rejects_missing_attribution_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "datasets": [
                            {
                                "id": "attributed-source",
                                "url": "https://example.org",
                                "license": "CC-BY-2.0-FR",
                                "version": "1",
                                "approval_status": "approved",
                                "license_url": "https://example.org/license",
                                "rights_holder": "Example Dataset Authors",
                                "snapshot_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                                "acquired_at": "2026-12-01",
                                "training_use": "allowed",
                                "commercial_use": "allowed",
                                "privacy_review": "passed",
                                "provenance_review": "passed",
                                "reviewer": "ALPHA data review",
                                "reviewed_at": "2026-12-15",
                                "attribution_required": True,
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            raw = root / "raw.jsonl"
            with raw.open("w", encoding="utf-8") as handle:
                for index in range(4):
                    handle.write(
                        json.dumps(
                            {
                                "source_id": "attributed-source",
                                "document_id": f"doc-{index}",
                                "text": f"متن آزمایشی مستقل شماره {index}",
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
            with self.assertRaisesRegex(ValueError, "attribution metadata"):
                prepare(raw, manifest, root / "prepared.jsonl")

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
                                "license_url": "https://example.org/license",
                                "rights_holder": "Example Dataset Authors",
                                "snapshot_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                                "acquired_at": "2026-12-01",
                                "training_use": "allowed",
                                "commercial_use": "allowed",
                                "privacy_review": "passed",
                                "provenance_review": "passed",
                                "reviewer": "ALPHA data review",
                                "reviewed_at": "2026-12-15",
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

    def test_rejects_approved_source_without_complete_rights_and_privacy_evidence(self):
        from alpha_vip.prepare_corpus import approved_sources

        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(
                json.dumps({
                    "datasets": [{
                        "id": "incomplete",
                        "url": "https://example.org/data",
                        "license": "CC0-1.0",
                        "version": "1",
                        "approval_status": "approved"
                    }]
                }),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "missing required evidence"):
                approved_sources(manifest)

    def test_rejects_source_without_explicit_commercial_clearance(self):
        from alpha_vip.prepare_corpus import approved_sources

        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            source = {
                "id": "no-commercial-clearance",
                "url": "https://example.org/data",
                "license": "CC0-1.0",
                "license_url": "https://example.org/license",
                "rights_holder": "Example Authors",
                "version": "1",
                "snapshot_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "acquired_at": "2026-12-01",
                "training_use": "allowed",
                "commercial_use": "unknown",
                "privacy_review": "passed",
                "provenance_review": "passed",
                "reviewer": "ALPHA reviewer",
                "reviewed_at": "2026-12-15",
                "approval_status": "approved",
            }
            manifest.write_text(json.dumps({"datasets": [source]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "commercial_use"):
                approved_sources(manifest)

    def test_prepares_audited_multilingual_evaluation_split_without_training_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            source = {
                "id": "licensed-multilingual",
                "url": "https://example.org/multilingual",
                "license": "CC0-1.0",
                "version": "1.0",
                "approval_status": "approved",
                "license_url": "https://example.org/license",
                "rights_holder": "Example Dataset Authors",
                "snapshot_sha256": "a" * 64,
                "acquired_at": "2026-12-01",
                "training_use": "allowed",
                "commercial_use": "allowed",
                "privacy_review": "passed",
                "provenance_review": "passed",
                "reviewer": "ALPHA data review",
                "reviewed_at": "2026-12-15",
                "languages": ["fa", "en"],
            }
            manifest.write_text(json.dumps({"datasets": [source]}), encoding="utf-8")
            raw = root / "raw.jsonl"
            with raw.open("w", encoding="utf-8") as handle:
                for index, (language, text) in enumerate([
                    ("fa", "متن فارسی مستقل برای ارزیابی شماره یک."),
                    ("fa", "متن فارسی مستقل برای ارزیابی شماره دو."),
                    ("en", "Independent English evaluation document one."),
                    ("en", "Independent English evaluation document two."),
                ]):
                    handle.write(json.dumps({
                        "source_id": source["id"],
                        "document_id": f"doc-{index}",
                        "language": language,
                        "text": text,
                    }, ensure_ascii=False) + "\\n")
            output = root / "evaluation.jsonl"
            report = prepare(raw, manifest, output, seed=7, evaluation_only=True)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(report["status"], "prepared_for_evaluation")
            self.assertEqual({row["language"] for row in rows}, {"fa", "en"})
            self.assertEqual({row["split"] for row in rows}, {"test"})
            self.assertEqual(report["source_registry"][source["id"]]["languages"], ["fa", "en"])
            self.assertEqual(report["prepared_output_sha256"], __import__("hashlib").sha256(output.read_bytes()).hexdigest())

    def test_evaluation_preparation_rejects_undeclared_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            source = {
                "id": "licensed-source",
                "url": "https://example.org/data",
                "license": "CC0-1.0",
                "version": "1.0",
                "approval_status": "approved",
                "license_url": "https://example.org/license",
                "rights_holder": "Example Dataset Authors",
                "snapshot_sha256": "a" * 64,
                "acquired_at": "2026-12-01",
                "training_use": "allowed",
                "commercial_use": "allowed",
                "privacy_review": "passed",
                "provenance_review": "passed",
                "reviewer": "ALPHA data review",
                "reviewed_at": "2026-12-15",
                "languages": ["fa"],
            }
            manifest.write_text(json.dumps({"datasets": [source]}), encoding="utf-8")
            raw = root / "raw.jsonl"
            raw.write_text(json.dumps({
                "source_id": source["id"], "document_id": "doc-1",
                "language": "de", "text": "Ein deutscher Testsatz.",
            }, ensure_ascii=False) + "\\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not declared"):
                prepare(raw, manifest, root / "evaluation.jsonl", evaluation_only=True)


if __name__ == "__main__":
    unittest.main()
