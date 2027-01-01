import unittest
from unittest.mock import patch

from alpha_vip.gpu_preflight import gpu_preflight


class GPUPreflightTests(unittest.TestCase):
    def test_refuses_cpu_only_host(self):
        with patch("alpha_vip.gpu_preflight.torch.cuda.is_available", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "CUDA is unavailable"):
                gpu_preflight()

    def test_rejects_negative_memory_requirement(self):
        with self.assertRaisesRegex(ValueError, "non-negative"):
            gpu_preflight(-1)

    def test_requires_minimum_free_vram(self):
        class Properties:
            name = "Mock GPU"

        with (
            patch("alpha_vip.gpu_preflight.torch.cuda.is_available", return_value=True),
            patch("alpha_vip.gpu_preflight.torch.cuda.get_device_properties", return_value=Properties()),
            patch("alpha_vip.gpu_preflight.torch.cuda.mem_get_info", return_value=(2 * 1024**3, 8 * 1024**3)),
        ):
            with self.assertRaisesRegex(RuntimeError, "insufficient free GPU memory"):
                gpu_preflight(min_free_gib=4)


if __name__ == "__main__":
    unittest.main()
