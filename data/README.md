# ALPHA multilingual training data

This directory is the auditable entry point for ALPHA's from-scratch multilingual pretraining corpus.

## Non-negotiable admission rules

1. Never ingest a source until its exact release, language/locale, source URL, license text, attribution requirements, redistribution rules, and collection date are recorded in `manifest.json`.
2. A dataset's hosting platform or the phrase "open" is not a license. Verify the license of the exact files and every component.
3. Keep source-level provenance through normalization, deduplication, filtering, and train/validation/test splitting.
4. Exclude sources with unclear rights, conflicting terms, non-commercial-only restrictions (unless the project is explicitly restricted to that use), or missing provenance.
5. Keep evaluation sets disjoint from training data. Record contamination checks.
6. Do not upload private, personal, or sensitive data. Apply PII filtering and safety review.
7. Do not claim "all languages" coverage from a small number of datasets. Track per-language token counts and quality independently.

## Candidate sources (not yet downloaded or admitted)

| Source | Potential use | Published license evidence | Admission status |
|---|---|---|---|
| Wikimedia Wikipedia dumps | Monolingual article text across many Wikipedia language editions | GFDL and CC BY-SA 3.0 are stated for original text; review current Wikimedia terms and edition-level notices | Legal/provenance review required before ingestion |
| OPUS Wikimedia translations | Parallel text; useful for translation evaluation or carefully governed training | OPUS lists CC BY-SA 4.0 for its Wikimedia corpus | Legal review and attribution/share-alike plan required |
| Mozilla Common Voice | Speech transcripts and speech tasks; not a substitute for broad prose pretraining | Mozilla documents language datasets as CC0-1.0; verify exact dataset/version and locale at download | Candidate; access/download and version audit required |

Sources:
- Wikimedia dump terms: https://dumps.wikimedia.org/legal.html
- OPUS Wikimedia corpus: https://opus.nlpl.eu/datasets/wikimedia
- Common Voice dataset documentation: https://common-voice.github.io/common-voice-docs/en/datasets/
- Common Voice data rights: https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/

## Current status

No corpus has been downloaded, legally admitted, or used for training by this commit. The candidate sources above are leads, not an assertion that the final ALPHA corpus is ready. Common Voice is primarily speech/ASR data; only appropriately licensed text/transcripts should be considered for language-model training.

## Required corpus pipeline

1. Download exact, version-pinned source snapshots.
2. Verify checksums and preserve original files read-only.
3. Parse and normalize Unicode without destroying script distinctions, diacritics, or meaningful orthography.
4. Language-identify and route by BCP-47/ISO language identifiers; retain dialect/locale metadata.
5. Remove boilerplate, spam, malformed records, PII, and unsafe material under documented policies.
6. Deduplicate exact and near-duplicate content across sources and splits.
7. Create leakage-resistant train/validation/test splits by document/source, not random lines.
8. Produce per-language and per-script statistics; prevent high-resource languages from drowning out low-resource ones.
9. Generate a signed corpus report and a machine-readable manifest before training.

## Training hardware gate

The Galaxy A11 is a deployment/test target, not a pretraining machine. Pretraining requires a rented or owned GPU environment with adequate VRAM, RAM, fast storage, and a persistent workspace. No paid GPU instance should be launched without an account, budget, and explicit billing authorization. Training must resume from checkpoints and log exact code/data/config hashes.

## Release gate

Training starts only when: (a) data rights are cleared, (b) corpus manifest and split hashes exist, (c) tokenizer has passed multilingual round-trip tests, (d) model and training tests pass, and (e) a GPU budget/hardware target is approved. A VIP claim additionally requires held-out per-language evaluations and reproducible reports.
