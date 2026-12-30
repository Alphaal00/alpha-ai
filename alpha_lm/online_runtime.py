"""Lazy thread-safe inference runtime for ALPHA-native online weights."""
import os
import threading
from pathlib import Path

_LOCK = threading.RLock()
_MODEL = None
_MODEL_KEY = None


class ModelUnavailable(RuntimeError):
    """No usable ALPHA-native model is available."""


def _checkpoint_path():
    value = os.environ.get("ALPHA_MODEL_CHECKPOINT", "artifacts/alpha-lm.pt")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[1] / path
    return path.resolve()


def model_status():
    path = _checkpoint_path()
    with _LOCK:
        loaded = _MODEL is not None
    if not path.is_file():
        return {"ready": False, "checkpoint_present": False, "checkpoint": str(path),
                "device": "unavailable", "reason": "trained ALPHA-LM checkpoint is missing"}
    try:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return {"ready": False, "checkpoint_present": True, "checkpoint": str(path),
                "device": "unavailable", "reason": "PyTorch is not installed"}
    return {"ready": loaded, "checkpoint_present": True, "checkpoint": str(path),
            "device": device,
            "reason": None if loaded else "checkpoint will be validated and loaded on first chat"}


def _load():
    global _MODEL, _MODEL_KEY
    path = _checkpoint_path()
    if not path.is_file():
        raise ModelUnavailable(
            "ALPHA-LM is not deployed: trained checkpoint not found. "
            "Configure ALPHA_MODEL_CHECKPOINT on the ALPHA inference server."
        )
    key = (str(path), path.stat().st_mtime_ns, path.stat().st_size)
    with _LOCK:
        if _MODEL is not None and _MODEL_KEY == key:
            return _MODEL
        try:
            import torch
            from .inference import load_model
            payload = torch.load(path, map_location="cpu", weights_only=True)
            training = payload.get("training") if isinstance(payload, dict) else None
            if not isinstance(training, dict) or int(training.get("steps", 0)) < 1:
                raise ModelUnavailable("Checkpoint has no completed training-step metadata.")
            model = load_model(path, device="auto")
        except ModelUnavailable:
            raise
        except Exception as error:
            raise ModelUnavailable(f"ALPHA-LM checkpoint could not be loaded: {error}") from error
        _MODEL, _MODEL_KEY = model, key
        return _MODEL


def generate(prompt, max_new_tokens=None):
    from .tokenizer import decode, encode
    configured_limit = os.environ.get("ALPHA_MAX_NEW_TOKENS", "192")
    limit = int(configured_limit if max_new_tokens is None else max_new_tokens)
    if not 1 <= limit <= 2048:
        raise ValueError("ALPHA_MAX_NEW_TOKENS must be between 1 and 2048")
    model = _load()
    try:
        import torch
    except ImportError as error:
        raise ModelUnavailable("PyTorch is not installed on the inference host.") from error
    tokenizer = getattr(model, "tokenizer", None)
    prompt_ids = (tokenizer.encode(prompt, add_bos=True, add_eos=False)
                  if tokenizer is not None else encode(prompt, add_bos=True, add_eos=False))
    prompt_ids = prompt_ids[-model.config.context_length:]
    parameter = next(model.parameters())
    input_ids = torch.tensor([prompt_ids], dtype=torch.long, device=parameter.device)
    try:
        with torch.inference_mode():
            output_ids = model.generate(
                input_ids, max_new_tokens=limit,
                temperature=float(os.environ.get("ALPHA_TEMPERATURE", "0.7")),
                top_k=int(os.environ.get("ALPHA_TOP_K", "40")),
            )[0].tolist()
    except Exception as error:
        raise ModelUnavailable(f"ALPHA-LM inference failed: {error}") from error
    new_ids = output_ids[len(prompt_ids):]
    answer = tokenizer.decode(new_ids) if tokenizer is not None else decode(new_ids)
    return answer.strip()


def reset_model_cache():
    global _MODEL, _MODEL_KEY
    with _LOCK:
        _MODEL = None
        _MODEL_KEY = None
