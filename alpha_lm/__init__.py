"""ALPHA language-model package with lazy model imports.

The HTTP API and health endpoint must start even before the trained ALPHA-LM
checkpoint and PyTorch runtime are provisioned. Import the heavyweight model
only when callers explicitly request its classes.
"""

__all__ = ["ALPHALM", "ModelConfig"]


def __getattr__(name):
    if name in __all__:
        from .model import ALPHALM, ModelConfig
        return {"ALPHALM": ALPHALM, "ModelConfig": ModelConfig}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
