import unittest

from neural_core import evaluate, predict, train


class NeuralCoreTests(unittest.TestCase):
    def test_training_from_scratch(self):
        model = train(epochs=250)
        label, confidence = predict("سلام", model)
        self.assertEqual(label, "greeting")
        self.assertGreater(confidence, 0.50)
        self.assertEqual(model["format"], 2)
        self.assertEqual(model["architecture"],
                         "sparse word+char ngrams -> tanh MLP -> softmax")

    def test_unknown_text_is_not_forced(self):
        model = train(epochs=250)
        label, confidence = predict("کوانتوم فوتونیک", model)
        self.assertIsNone(label)
        self.assertEqual(confidence, 0.0)

    def test_held_out_evaluation_report(self):
        report = evaluate(epochs=100)
        self.assertGreater(report["total"], 0)
        self.assertGreaterEqual(report["accuracy"], 0.0)
        self.assertLessEqual(report["accuracy"], 1.0)
        self.assertEqual(set(report["per_label"]), {
            "greeting", "thanks", "identity", "help", "wellbeing"
        })


if __name__ == "__main__":
    unittest.main()
