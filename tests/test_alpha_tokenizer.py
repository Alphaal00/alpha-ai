import tempfile
import unittest
from pathlib import Path

from alpha_tokenizer import AlphaBPETokenizer


class AlphaTokenizerTests(unittest.TestCase):
    def setUp(self):
        self.texts = [
            "Hello world! This is ALPHA.",
            "سلام جهان! این هسته آلفاست.",
            "مرحبا بالعالم، هذا نموذج ألفا.",
            "你好，世界！这是阿尔法。",
            "こんにちは世界。アルファです。",
            "नमस्ते दुनिया! अल्फा मॉडल।",
            "Привет, мир! Это Альфа.",
            "Hello world! سلام جهان!",
        ]
        self.tokenizer = AlphaBPETokenizer.train(
            self.texts, vocab_size=360, min_frequency=2
        )

    def test_round_trip_multiple_scripts_and_directions(self):
        samples = [
            "Hello, world!",
            "سلام دنیا؛ آلفا",
            "مرحبا بالعالم",
            "עברית וטקסט RTL",
            "你好，世界",
            "こんにちは世界",
            "नमस्ते दुनिया",
            "Привет, мир",
            "ქართული ენა",
            "தமிழ் மொழி",
            "বাংলা ভাষা",
            "🙂🚀",
        ]
        for sample in samples:
            with self.subTest(sample=sample):
                self.assertEqual(self.tokenizer.decode(self.tokenizer.encode(sample)), sample)

    def test_byte_fallback_encodes_unseen_unicode(self):
        unseen = "𐍈 🛰️ ພາສາລາວ"
        self.assertEqual(self.tokenizer.decode(self.tokenizer.encode(unseen)), unseen)

    def test_save_load_preserves_encoding(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tokenizer.json"
            self.tokenizer.save(path)
            loaded = AlphaBPETokenizer.load(path)
            sample = "سلام 🌍 multilingual"
            self.assertEqual(loaded.encode(sample), self.tokenizer.encode(sample))
            self.assertEqual(loaded.decode(loaded.encode(sample)), sample)

    def test_rejects_invalid_vocabulary_size(self):
        with self.assertRaises(ValueError):
            AlphaBPETokenizer.train(["text"], vocab_size=128)

    def test_empty_training_rejected(self):
        with self.assertRaises(ValueError):
            AlphaBPETokenizer.train(["", " "], vocab_size=256)


if __name__ == "__main__":
    unittest.main()
