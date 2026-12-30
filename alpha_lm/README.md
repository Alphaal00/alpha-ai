# ALPHA-LM v1

ALPHA-LM is the first general next-token language-model architecture in the
ALPHA AI 7.0 development branch. It is a decoder-only causal Transformer with
learned token/position embeddings, pre-normalized attention and MLP blocks,
GELU activation, tied input/output token weights, and an autoregressive
next-token objective.

## Independence and scope

- Parameters are initialized randomly; no pretrained weights are loaded.
- The tokenizer is a deterministic UTF-8 byte tokenizer (258 token IDs).
- No external AI API or hosted inference provider is called.
- The corpus is supplied by the project owner; this code does not download data.
- The model is a foundation implementation, not a trained or validated assistant.
- Training requires PyTorch and a suitable workstation or cloud GPU. The
  Galaxy A11 is not a realistic device for training this model.
- A checkpoint does not exist until training completes successfully.

## Data

Prepare a UTF-8 plain-text corpus containing material that ALPHA is permitted
to learn from. Use original writing, public-domain texts, or material with
clear licenses and permissions. Exclude private conversations and personal
records unless their use has been explicitly authorized and privacy-reviewed.
Keep a separate validation corpus or reserve a held-out tail of the corpus;
never report training loss as generalization quality.

## Train

```sh
python -m pip install -r requirements-alpha-lm.txt
python -m alpha_lm.train --corpus data/alpha_fa.txt --output artifacts/alpha-lm.pt
```

Defaults are deliberately small (4 layers, 4 attention heads, width 128,
context 256) for a first architecture smoke-test. They are not competitive
frontier-model scale. Increase capacity only with measured compute and data.

## Checkpoint

The saved checkpoint records the architecture config, model state, seed,
corpus character count, tokenizer version, and a flag confirming random
initialization. It contains learned weights only after a real training run.

## Local inference

After a training run creates a checkpoint, load it without a hosted model
provider:

```python
from alpha_lm.inference import load_model, generate_text

model = load_model("artifacts/alpha-lm.pt", device="auto")
answer = generate_text(model, "سلام، خودت را معرفی کن:", max_new_tokens=120)
print(answer)
```

The loader validates the checkpoint format and uses PyTorch's
`weights_only=True` loading mode. The model still needs meaningful training
data and evaluation before its generated text can be considered useful.
