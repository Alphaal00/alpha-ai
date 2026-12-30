import unittest

from alpha_lm.distillation import clean_records, validate_record


def valid_record(**updates):
    row = {
        "prompt": "توضیح بده شبکه عصبی چیست؟",
        "response": "شبکه عصبی یک مدل محاسباتی الهام‌گرفته از ساختار نورون‌هاست.",
        "teacher": "test-teacher",
        "model": "test-model",
        "rights_basis": "owner-authored",
        "license": "original test fixture",
    }
    row.update(updates)
    return row


class DistillationDataTests(unittest.TestCase):
    def test_accepts_permitted_teacher_example(self):
        row = validate_record(valid_record())
        self.assertEqual(row["model"], "test-model")
        self.assertEqual(row["rights_basis"], "owner-authored")

    def test_rejects_missing_permission_basis(self):
        row = valid_record(rights_basis="")
        with self.assertRaises(ValueError):
            validate_record(row)

    def test_rejects_possible_email_and_secret(self):
        with self.assertRaises(ValueError):
            validate_record(valid_record(response="contact person@example.com for help"))
        with self.assertRaises(ValueError):
            validate_record(valid_record(response="token sk-abcdefghijklmnopqrstuvwxyz123456"))

    def test_cleaner_deduplicates_and_reports_rejections(self):
        row = valid_record()
        accepted, rejected = clean_records([
            (1, row), (2, row), (3, valid_record(rights_basis="unknown")),
        ])
        self.assertEqual(len(accepted), 1)
        self.assertEqual(len(rejected), 2)
        self.assertIn("duplicate", rejected[0]["reason"])


try:
    import torch  # noqa: F401
    from alpha_lm.distill_train import (
        encode_supervised_chunks, encode_supervised_sample,
    )
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False


@unittest.skipUnless(HAS_TORCH, "PyTorch is required for student-training tests")
class StudentEncodingTests(unittest.TestCase):
    def test_prompt_loss_is_masked_and_answer_loss_is_kept(self):
        encoded = encode_supervised_sample(valid_record(
            prompt="P", response="Answer text long enough."
        ), context_length=128)
        self.assertEqual(encoded["targets"][0], -100)
        self.assertTrue(all(
            token != -100 for token in encoded["targets"][1:]
        ))

    def test_long_persian_sample_is_split_into_context_windows(self):
        row = valid_record(prompt="پرسش " * 30, response="پاسخ آموزشی " * 30)
        chunks = encode_supervised_chunks(row, context_length=64)
        self.assertGreater(len(chunks), 1)
        target_count = 0
        for chunk in chunks:
            self.assertLessEqual(len(chunk["input_ids"]), 64)
            self.assertTrue(any(token != -100 for token in chunk["targets"]))
            target_count += sum(token != -100 for token in chunk["targets"])
        self.assertEqual(target_count, len(row["response"].encode("utf-8")) + 1)

    def test_rejects_context_too_small(self):
        with self.assertRaises(ValueError):
            encode_supervised_chunks(valid_record(), context_length=4)


if __name__ == "__main__":
    unittest.main()
