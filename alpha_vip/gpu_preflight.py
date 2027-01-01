"""Fail-closed preflight for a cloud GPU training host; does not start training."""
import argparse
import json

import torch

from .model import AlphaLanguageModel, ModelConfig


def gpu_preflight(min_free_gib=0.0, config=None):
    if min_free_gib < 0:
        raise ValueError("min_free_gib must be non-negative")
    if not torch.cuda.is_available():
        raise RuntimeError(
            "CUDA is unavailable. This preflight does not start CPU training; "
            "use a CUDA-enabled cloud GPU runtime."
        )

    device = torch.device("cuda:0")
    properties = torch.cuda.get_device_properties(device)
    free_bytes, total_bytes = torch.cuda.mem_get_info(device)
    free_gib = free_bytes / (1024 ** 3)
    total_gib = total_bytes / (1024 ** 3)
    if free_gib < min_free_gib:
        raise RuntimeError(
            f"insufficient free GPU memory: {free_gib:.2f} GiB available; "
            f"{min_free_gib:.2f} GiB required"
        )

    model_config = config or ModelConfig()
    model_config.validate()
    model = AlphaLanguageModel(model_config).to(device)
    parameter_count = model.parameter_count()
    del model
    torch.cuda.empty_cache()

    return {
        "status": "gpu_preflight_passed_not_trained",
        "device": properties.name,
        "cuda_version": torch.version.cuda,
        "torch_version": torch.__version__,
        "total_vram_gib": round(total_gib, 3),
        "free_vram_gib": round(free_gib, 3),
        "minimum_free_vram_gib": min_free_gib,
        "model_parameters": parameter_count,
        "model_config": model_config.__dict__,
        "weights_origin": "random_initialization",
        "training_started": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-free-gib", type=float, default=0.0)
    parser.add_argument("--block-size", type=int, default=128)
    parser.add_argument("--d-model", type=int, default=128)
    parser.add_argument("--n-heads", type=int, default=4)
    parser.add_argument("--n-layers", type=int, default=4)
    args = parser.parse_args()
    config = ModelConfig(
        block_size=args.block_size,
        d_model=args.d_model,
        n_heads=args.n_heads,
        n_layers=args.n_layers,
    )
    print(json.dumps(gpu_preflight(args.min_free_gib, config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
