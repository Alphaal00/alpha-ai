import tempfile
import unittest
from pathlib import Path
from alpha_local_core import LocalNeuralCore, UNKNOWN_REPLY

class LocalNeuralCoreTests(unittest.TestCase):
    def test_training_predicts_known_intents(self):
        model=LocalNeuralCore.train(epochs=450)
        self.assertEqual(model.predict("سلام")[0],"greeting")
        self.assertEqual(model.predict("تو کی هستی")[0],"identity")
        self.assertEqual(model.predict("وضعیت موتور")[0],"status")

    def test_weights_round_trip(self):
        model=LocalNeuralCore.train(epochs=300)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"weights.json"
            model.save(path)
            loaded=LocalNeuralCore.load(path)
            self.assertEqual(model.predict("سلام")[0],loaded.predict("سلام")[0])

    def test_reply_is_bounded_and_explicit(self):
        model=LocalNeuralCore.train(epochs=500)
        self.assertNotEqual(model.reply("سلام"),UNKNOWN_REPLY)
        self.assertIsInstance(model.reply("quantum chromodynamics"),str)

if __name__=="__main__": unittest.main()
