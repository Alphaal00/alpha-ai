# ALPHA AI — Internationalization and Multilingual Model Roadmap

**Status: DESIGN / SOURCE REVIEW — NOT YET TRAINED OR RELEASE-READY**

## Objective

Evolve ALPHA-LM from a Persian-first foundation into a multilingual language model while preserving measurable Persian quality. Internationalization is a staged engineering and governance program, not a claim that multilingual capability already exists.

## Language rollout

| Stage | Language scope | Gate |
|---|---|---|
| 0 — Foundation | Persian (fa) and English (en) | Unicode/tokenizer checks, source rights and privacy approval, language-specific held-out evaluation |
| 1 — Regional expansion | Arabic (ar), Turkish (tr), Kurdish (ku), Azerbaijani (az), Urdu (ur) | Adequate lawful data, script coverage, dialect/variant labels, independent evaluation |
| 2 — Broad international | French (fr), German (de), Spanish (es), Portuguese (pt), Russian (ru), Chinese (zh), Hindi (hi) | Per-language data sufficiency, script/normalization tests, balanced sampling and quality gates |
| 3 — Additional languages | Add only languages with verified data and evaluation capacity | Explicit approval and benchmark coverage before inclusion |

The list is a planning target, not a statement that all languages are currently supported or that suitable datasets have been approved.

## Data governance for every language

Every dataset component must have an exact upstream identity/version, source URL, license/permission evidence, intended-use review (including commercial model training where relevant), attribution obligations, privacy review, named reviewer, review date and SHA-256. A license label on an aggregator page is not sufficient proof for all constituent materials.

Exclude or quarantine private conversations, credentials, personal/sensitive information, scraped social-media material without a documented lawful basis, unidentified third-party contributions, and sources whose rights or provenance are unclear. No source enters training until both rights review and privacy review pass.

## Corpus design

- Preserve UTF-8 and Unicode; test NFC/NFKC handling deliberately rather than applying destructive normalization globally.
- Retain language, script, source, license, domain, and quality metadata for every document.
- Deduplicate exact and near-duplicate content across all languages to reduce leakage.
- Split by source/document before chunking; no document or near-duplicate family may cross train, validation, and test.
- Keep a separate held-out test set for each language and report macro averages as well as per-language scores.
- Prevent English or high-resource languages from overwhelming Persian and lower-resource languages through documented sampling weights and ablation experiments.
- Evaluate Persian morphology, half-space/ZWNJ, Arabic/Persian character variants, RTL punctuation, mixed-script text, numerals, code-switching, and regional spelling variants.
- Evaluate each language on factuality, instruction following, reasoning, safety, toxicity, privacy leakage, and calibration; publish sample counts and confidence intervals.

## Model and product engineering

- Keep ALPHA's tokenizer and model weights trained from random initialization; do not silently import external model weights.
- Measure tokenizer fertility and sequence-length inflation per language before selecting vocabulary size and sampling policy.
- Maintain a shared multilingual backbone with language-specific evaluation suites; do not claim parity based on one aggregate score.
- Internationalize the product UI with locale-aware dates/numbers, language selection, Unicode-safe input/output, RTL/LTR layout, accessibility, and translated legal/privacy notices.
- Keep model language capability separate from UI translation: a translated interface does not prove the model can reason well in that language.

## Release gates

1. Source-by-source rights and privacy clearance.
2. Reproducible corpus audit and leakage checks.
3. Training run metadata, code revision, data hashes, tokenizer revision, and compute configuration recorded.
4. Per-language benchmark results meet predeclared thresholds.
5. Safety, privacy, security, latency, memory, and stability tests pass.
6. Human review by competent speakers for each release language.
7. Model card and dataset documentation state limitations and supported language levels accurately.

## Current status

No multilingual corpus has been assembled, no language component in this roadmap is pre-approved, and no ALPHA-LM checkpoint has been trained. The next actionable task is a source-by-source inventory for the first expansion languages, beginning with English alongside Persian, without downloading or training on unreviewed sources.
