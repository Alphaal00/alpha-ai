import unittest
from neural_core import predict, train

class NeuralCoreTests(unittest.TestCase):
    def test_training_from_scratch(self):
        model = train(epochs=250)
        label, confidence = predict("سلام", model)
        self.assertEqual(label, "greeting")
        self.assertGreater(confidence, 0.50)

    def test_unknown_text_is_not_forced(self):
        model = train(epochs=250)
        label, confidence = predict("کوانتوم فوتونیک", model)
        self.assertIsNone(label)
        self.assertEqual(confidence, 0.0)

if __name__ == "__main__":
    unittest.main()
