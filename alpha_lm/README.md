# ALPHA-LM v2

ALPHA-LM is the first general next-token language-model architecture in the
ALPHA AI 7.1 development branch. It is a decoder-only causal Transformer with
pre-RMSNorm, rotary position embeddings (RoPE), grouped-query causal
attention, SwiGLU feed-forward blocks, tied input/output token weights, and an
autoregressive next-token objective.

## Independence and scope

- Parameters are initialized randomly; no third-party pretrained weights are loaded.
- The tokenizer is ALPHA's corpus-trained byte-fallback BPE (`alpha-bpe-v1`). It learns merges from the supplied UTF-8 corpus, while retaining byte fallback so unseen Persian or mixed-language text can still be encoded losslessly. Its vocabulary is stored inside each checkpoint and must travel with the matching model weights.
- External teacher/judge calls are optional data-preparation and evaluation tools only.
- The ALPHA inference path does not call an external AI API or hosted provider.
- The model is a foundation implementation, not a trained or validated frontier model.
- Training requires PyTorch and a suitable workstation or cloud GPU. The
  Galaxy A11 is not a realistic device for training this model.
- A checkpoint does not exist until training completes successfully.

## Data rights and privacy

Use original owner-authored prompts, public-domain material, or data for which
the required license or permission has been verified. Teacher output can only
be reused when the applicable provider terms and local law permit that use.
The command requires an explicit rights-basis and license reference; those
values are operator attestations, not legal verification performed by code.

Do not place private conversations, SQLite memory, passwords, API keys, personal
records, or confidential material in prompt files. The teacher client reads only
the explicitly supplied prompt JSONL file. The cleaner rejects common email
addresses and credential patterns, but this is not a complete privacy scanner:
review the dataset before training. Keep raw and cleaned datasets in controlled
storage. Never commit secrets, private datasets, or trained checkpoints.

## Teacher-to-student pipeline

### 1. Prepare prompts

Create a UTF-8 JSONL file with one prompt per line. Example:

```jsonl
{"id":"fa-001","prompt":"به زبان ساده توضیح بده یادگیری ماشین چیست و یک مثال آموزشی ارائه کن."}
{"id":"fa-002","prompt":"تفاوت حافظه کوتاه‌مدت و حافظه بلندمدت در رایانه چیست؟"}
```

Do not include personal or confidential input. The prompt file is the only
content sent to the configured teacher endpoint.

### 2. Generate teacher examples

The client supports an OpenAI-compatible endpoint, including a locally hosted
teacher model. Set the endpoint and model, then run:

```sh
export ALPHA_TEACHER_BASE_URL="https://your-provider.example/v1"
export ALPHA_TEACHER_MODEL="your-teacher-model"
export ALPHA_TEACHER_API_KEY="your-secret"
python -m alpha_lm.teacher \
  --prompts data/teacher-prompts.jsonl \
  --output data/teacher-raw.jsonl \
  --rights-basis provider-terms-permit \
  --license "verified provider output terms; record the applicable version"
```

Use provider-terms-permit only after verifying that the provider's current
terms permit the intended training use. Other accepted bases are
owner-authored, public-domain, and licensed. The key is read from the
environment and is never written into dataset records. Local endpoints may use
HTTP on localhost; remote endpoints must use HTTPS.

### 3. Clean and filter

```sh
python -m alpha_lm.distillation \
  --input data/teacher-raw.jsonl \
  --output data/teacher-clean.jsonl \
  --rejects reports/teacher-rejected.jsonl
```

The cleaner checks required provenance/permission fields, text lengths,
duplicate prompt-answer pairs, and common email/credential patterns. Rejected
records are reported by line number and reason, not copied into the rejects
report. Human review is still required before training.

### 4. Train the ALPHA student

Recommended: initialize from a prior ALPHA-native base-pretraining checkpoint.
The teacher's weights are never imported or copied.

```sh
python -m alpha_lm.distill_train \
  --dataset data/teacher-clean.jsonl \
  --init-checkpoint artifacts/alpha-lm-pretrained.pt \
  --output artifacts/alpha-lm-distilled.pt \
  --steps 1000
```

For a first smoke test only, omit init-checkpoint; the student then starts
from random initialization. This is supervised response training, not a
substitute for large-scale next-token pretraining. The training code masks
prompt tokens from the loss and learns on teacher response tokens plus EOS. Long
examples are split into disjoint context windows so each response token is
counted once. Only ALPHA-native checkpoint weights or random initialization
are accepted.

### 5. Evaluate on separate held-out data

Prepare a distinct cleaned JSONL validation file that was not used for training:

```sh
python -m alpha_lm.evaluate \
  --dataset data/teacher-heldout-clean.jsonl \
  --checkpoint artifacts/alpha-lm-distilled.pt \
  --output reports/alpha-lm-evaluation.json \
  --generate
```

Local evaluation reports response-token cross-entropy and perplexity. For an
optional second-model judge, configure a separate endpoint and model:

```sh
export ALPHA_JUDGE_API_KEY="your-judge-secret"
python -m alpha_lm.evaluate \
  --dataset data/teacher-heldout-clean.jsonl \
  --checkpoint artifacts/alpha-lm-distilled.pt \
  --output reports/alpha-lm-judged.json \
  --generate \
  --judge-base-url "https://judge-provider.example/v1" \
  --judge-model "your-judge-model"
```

The judge sees the held-out prompt, reference answer, and ALPHA-generated
answer. Judge scores are advisory and can be biased or inconsistent; use
human review and task-specific tests as well. Perplexity and judge scores do
not establish frontier-level capability.

## Original from-scratch pretraining

For general language acquisition, run base next-token pretraining first:

```sh
python -m alpha_lm.train \
  --corpus data/alpha-permitted-pretraining.txt \
  --output artifacts/alpha-lm-pretrained.pt
```

Use a separate held-out corpus and record data provenance. Teacher distillation
should refine an ALPHA-native base model; it does not replace broad, diverse
pretraining.

## Checkpoint and local inference

The checkpoint stores the ALPHA architecture config, student state, seed,
training objective, dataset sample counts, teacher model names, and whether
initialization was random or from an ALPHA checkpoint. Teacher weights are
never part of the checkpoint.

```python
from alpha_lm.inference import load_model, generate_text

model = load_model("artifacts/alpha-lm-distilled.pt", device="auto")
answer = generate_text(model, "سلام، خودت را معرفی کن:", max_new_tokens=120)
print(answer)
```

The loader validates the checkpoint format and uses PyTorch's
weights_only=True loading mode. Current checkpoints use ALPHA's corpus-trained
byte-fallback BPE tokenizer. Its multilingual coverage is lossless at the UTF-8
byte level, but compression quality and language fairness still require
large, representative corpus benchmarks.


## Alpha BPE training

The pretraining command first holds out the final 5% of the corpus, then learns
the tokenizer from the training portion only. The held-out validation text is
encoded with that tokenizer and is not used to fit vocabulary merges or model
parameters. Example:

```bash
python -m alpha_lm.train --corpus data/alpha_fa.txt --output artifacts/alpha-lm.pt --vocab-size 2048
```

The checkpoint stores both the randomly initialized-then-trained ALPHA weights
and the exact BPE merge table. Inference loads that tokenizer from the checkpoint;
do not substitute a different tokenizer. The BPE implementation is a compact
first version and should be benchmarked on a large, diverse Persian corpus before
claiming production-grade tokenization quality.
