import os
import tempfile
import unittest
from unittest.mock import patch

from alpha_lm import online_runtime


class OnlineRuntimeTests(unittest.TestCase):
    def tearDown(self):
        online_runtime.reset_model_cache()

    def test_missing_checkpoint_is_not_ready(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = os.path.join(directory, "not-trained.pt")
            with patch.dict(os.environ, {"ALPHA_MODEL_CHECKPOINT": missing}):
                status = online_runtime.model_status()
                self.assertFalse(status["ready"])
                self.assertFalse(status["checkpoint_present"])
                with self.assertRaises(online_runtime.ModelUnavailable):
                    online_runtime.generate("سلام")

    def test_generation_requires_a_nonempty_checkpoint_setting(self):
        with self.assertRaises(ValueError):
            online_runtime.generate("سلام", max_new_tokens=0)


if __name__ == "__main__":
    unittest.main()
