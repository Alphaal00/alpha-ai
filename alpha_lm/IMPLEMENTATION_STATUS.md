# ALPHA AI — Implementation Status and Release Gates

**Status snapshot:** 2026-12-30  
**Branch:** `alpha-lm-v2-training-integration`  
**Pull request:** #31 — open, not merged

This file is an evidence-based implementation tracker. A checked-in design or passing software test is not evidence that a trained language model or production service exists.

## Phase tracker

| Phase | Current state | Evidence / remaining gate |
|---|---|---|
| ALPHA-native model architecture | Implemented in code; experimental | Decoder-only Transformer, pre-RMSNorm, RoPE, GQA, SwiGLU, random initialization; still requires broader numerical/performance validation |
| ALPHA tokenizer | Implemented in code; experimental | Byte fallback BPE; Persian and mixed-script round-trip tests; tokenizer fit for supervised distillation now uses training rows only |
| Corpus governance | Implemented as fail-closed tooling | Rights approval, HTTPS evidence, privacy pass, reviewer/date, language tag and SHA-256 required; human verification remains outstanding |
| Persian/English source discovery | Candidate inventory only | No candidate source is approved; Naab components remain quarantined |
| Multilingual preparation | Metadata and normalization implemented | No multilingual corpus assembled; language-specific held-out datasets and human review remain outstanding |
| Base pretraining | Not started | Requires approved corpus files, audited manifest, budgeted GPU compute and reproducible run |
| Supervised instruction training | Pipeline implemented; not executed | Requires approved prompt/response data and explicit permission; teacher outputs are optional data preparation only |
| Held-out test evaluation | Evaluator implemented | Test SHA-256 is checked; checkpoint must attest test exclusion; loss/perplexity do not establish reasoning or instruction quality |
| Capability and safety benchmarks | Not complete | Requires curated Persian/English tasks, expert human review, factuality, reasoning, safety and privacy-leakage evaluation |
| Online inference integration | Code path implemented; not production-ready | Runtime fails closed without a trained checkpoint; deploy and verify a real ALPHA-native checkpoint on persistent private storage |
| Multi-user security | Existing automated checks | Must continue to pass CI and receive deployment-level review |
| Android build | CI build succeeded on earlier PR head | Latest code changes still require a fresh CI run; successful build is not signed-store release verification |
| iOS/Desktop/Web release | Not release-verified in this model PR | Platform-specific build, signing, accessibility, localization and distribution gates remain |
| Public model release | Blocked | No trained checkpoint, benchmark report, model card or production inference verification |

## Non-negotiable release gates

1. Approve exact source components individually, including training rights and privacy.
2. Build and hash source-separated train, validation and test corpora; remove exact and near duplicates across splits.
3. Train from random initialization on budgeted GPU infrastructure and retain immutable run metadata.
4. Evaluate the untouched test split and separate Persian/English benchmark suites.
5. Complete expert human review, safety, privacy, security, latency, memory and stability tests.
6. Deploy the exact evaluated checkpoint to private persistent storage and verify online inference and tenant isolation.
7. Publish a model card, dataset documentation, limitations and platform-specific release artifacts only after all gates pass.

## Storage and secret handling

- Keep code, manifests, documentation, workflow definitions and non-sensitive reports in GitHub.
- Do not commit credentials, private datasets, raw personal data, signing keys or large checkpoints to ordinary Git.
- Use GitHub Secrets for CI credentials. Use private artifact/object storage or an appropriately sized release artifact for model weights; verify quotas before upload.
- GitHub repository contents are not ALPHA's runtime memory and do not replace persistent model-serving storage.

## Current blockers

- No source in the candidate register has passed independent rights and privacy review.
- No training corpus or trained checkpoint is present.
- No GPU training run has been launched.
- The latest evaluator and distillation leakage-guard changes require fresh CI validation.
- Production hosting, persistent checkpoint storage, load testing and platform release verification remain outstanding.

**Do not describe ALPHA-LM as trained, production-ready, globally capable, or released until the corresponding evidence exists.**
