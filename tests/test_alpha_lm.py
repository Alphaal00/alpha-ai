import unittest
from alpha_lm import generate, train

class AlphaLanguageModelTests(unittest.TestCase):
    def test_train_from_random_initialization(self):
        model = train("آلفا زبان را می آموزد. آلفا متن تولید می کند.", epochs=2, seed=3)
        self.assertEqual(model["architecture"], "character-context embedding MLP")
        self.assertGreater(model["training_characters"], 10)

    def test_generation_is_deterministic(self):
        model = train("آلفا زبان را می آموزد. آلفا متن تولید می کند.", epochs=2, seed=3)
        self.assertEqual(generate(model, "آلفا", 20, seed=9),
                         generate(model, "آلفا", 20, seed=9))

if __name__ == "__main__":
    unittest.main()
