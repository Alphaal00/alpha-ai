"""Safe checkpoint loading and local text generation for ALPHA-LM v2."""
from pathlib import Path

import torch

from .model import ALPHALM, ModelConfig
from .tokenizer import AlphaBPETokenizer, decode, encode

CHECKPOINT_FORMAT = "alpha-lm-v2"


def load_model(checkpoint_path, device="auto"):
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    payload = torch.load(
        Path(checkpoint_path), map_location=device, weights_only=True
    )
    if not isinstance(payload, dict) or payload.get("format") != CHECKPOINT_FORMAT:
        raise ValueError("unsupported or invalid ALPHA-LM checkpoint")
    config_data = payload.get("config")
    state_dict = payload.get("state_dict")
    if not isinstance(config_data, dict) or not isinstance(state_dict, dict):
        raise ValueError("checkpoint is missing config or state_dict")
    allowed = set(ModelConfig.__dataclass_fields__)
    if set(config_data) - allowed:
        raise ValueError("checkpoint contains unknown model configuration fields")
    config = ModelConfig(**config_data)
    model = ALPHALM(config).to(device)
    model.load_state_dict(state_dict, strict=True)
    tokenizer_data = payload.get("tokenizer")
    model.tokenizer = (
        AlphaBPETokenizer.from_dict(tokenizer_data)
        if tokenizer_data is not None else None
    )
    if model.tokenizer is not None and model.tokenizer.vocab_size != config.vocab_size:
        raise ValueError("checkpoint tokenizer and model vocabulary sizes differ")
    model.eval()
    return model


@torch.inference_mode()
def generate_text(model, prompt, max_new_tokens=128, temperature=0.8,
                  top_k=40, top_p=1.0):
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")
    if max_new_tokens < 0:
        raise ValueError("max_new_tokens cannot be negative")
    parameter = next(model.parameters())
    tokenizer = getattr(model, "tokenizer", None)
    prompt_ids = (
        tokenizer.encode(prompt, add_bos=True, add_eos=False)
        if tokenizer is not None
        else encode(prompt, add_bos=True, add_eos=False)
    )
    input_ids = torch.tensor(
        [prompt_ids], dtype=torch.long, device=parameter.device
    )
    output_ids = model.generate(
        input_ids,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        top_k=top_k,
        top_p=top_p,
    )
    return (
        tokenizer.decode(output_ids[0].tolist())
        if tokenizer is not None
        else decode(output_ids[0].tolist())
    )
