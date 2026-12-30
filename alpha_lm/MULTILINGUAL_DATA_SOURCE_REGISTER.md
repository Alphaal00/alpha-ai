# ALPHA-LM — Persian and International Data Source Register

**Status: CANDIDATES ONLY — ALL ENTRIES PENDING REVIEW — NONE APPROVED FOR TRAINING**

This register identifies candidate sources for research. Inclusion here is not a license grant, legal conclusion, or permission to download or train. Each exact release, component, and intended use must be reviewed independently.

## Persian candidates

| Candidate | Public reference | Initial review focus | Status |
|---|---|---|---|
| Persian Wikipedia dumps | https://dumps.wikimedia.org/fawiki/ | Applicable CC BY-SA terms, attribution, share-alike obligations, dump date, revision history and privacy | pending |
| Naab Persian corpus | https://huggingface.co/datasets/SLPL/naab | Mixed upstream components, license ambiguity, source-level provenance, social-media/Telegram and personal-data risks, split leakage | pending |
| OSCAR Persian subset | https://huggingface.co/datasets/oscar | Exact release/configuration, Common Crawl-derived source terms, filtering, provenance and privacy | pending |
| mC4 Persian subset | https://huggingface.co/datasets/mc4 | Exact release/configuration, Common Crawl provenance, source-level rights, personal-data screening and extraction terms | pending |
| Leipzig Corpora Persian collections | https://wortschatz.uni-leipzig.de/en/download | Exact corpus release, license/terms, source composition and privacy | pending |

## English and international candidates

| Candidate | Public reference | Initial review focus | Status |
|---|---|---|---|
| English Wikipedia dumps | https://dumps.wikimedia.org/enwiki/ | Applicable CC BY-SA terms, attribution, share-alike obligations, dump date and privacy | pending |
| Project Gutenberg | https://www.gutenberg.org/ | Work-by-work public-domain status in target jurisdictions, trademark/terms, edition provenance and regional copyright differences | pending |
| FineWeb | https://huggingface.co/datasets/HuggingFaceFW/fineweb | Exact version, upstream Common Crawl terms, dataset card and license scope, source-level rights and privacy | pending |
| OSCAR English subset | https://huggingface.co/datasets/oscar | Exact release/configuration, Common Crawl-derived source terms, filtering, provenance and privacy | pending |
| mC4 English subset | https://huggingface.co/datasets/mc4 | Exact release/configuration, Common Crawl provenance, source-level rights, personal-data screening and extraction terms | pending |
| MADLAD-400 | https://huggingface.co/datasets/google/madlad-400 | Exact version and license scope, upstream source provenance, language coverage, privacy and intended commercial training use | pending |

## Public metadata findings (research snapshot: 2026-12-30)

These findings concern public dataset/project documentation only. They are not a legal opinion and do not approve any raw corpus for ALPHA training.

| Candidate | Publicly documented fact | Consequence for ALPHA |
|---|---|---|
| Persian and English Wikipedia | Wikimedia states that most article text is reusable under CC BY-SA; attribution and share-alike conditions apply. Media can have separate licenses. See https://wikimediafoundation.org/what-we-do/wikimedia-projects/wikipedia/ and https://meta.wikimedia.org/wiki/Ask_a_question/FAQ/fa | Review exact dump and revision-level notices, preserve attribution, assess share-alike compatibility for the intended model/checkpoint distribution, and exclude media or non-compatible content. Not approved yet. |
| FineWeb | The FineWeb dataset card identifies ODC-By 1.0 for the released dataset: https://huggingface.co/datasets/HuggingFaceFW/fineweb | Dataset packaging/license metadata does not establish rights to every underlying Common Crawl work. Verify the exact version, notices and upstream/source risks before training. Not approved yet. |
| OSCAR | The project says it does not own extracted text; CC0 applies to packaging/annotations, while underlying text remains from third parties. See https://oscar-project.org/ and https://oscar-project.github.io/documentation/versions/mOSCAR/ | CC0 packaging must not be mistaken for a blanket license on source text. Require upstream provenance and rights/privacy screening. Not approved yet. |
| Leipzig Persian, mC4 Persian/English, MADLAD-400, Project Gutenberg | No sufficiently complete exact-release/source-level evidence has been recorded in this review snapshot. | Keep pending; do not infer training or commercial rights from a repository name or aggregator license field. |
| Naab | Its mixed-source and privacy risks are separately documented in `NAAB_SOURCE_REVIEW.md` and `NAAB_COMPONENT_INVENTORY.md`. | Keep all components quarantined until each source family is independently reviewed. |

## Required review record per candidate

Before any data is admitted to a training corpus, record:

1. Exact dataset name, immutable release/revision, configuration, language and subset.
2. Exact upstream source families and collection/extraction method; do not rely solely on aggregator metadata.
3. Full license text, terms, permission evidence and whether model training, modification, redistribution and intended commercial deployment are allowed.
4. Attribution, notice, share-alike and other downstream obligations with a compliance plan.
5. Privacy review, including personal/sensitive data screening, exclusion and deletion procedure, and lawful basis where applicable.
6. Named reviewer, review date, HTTPS evidence URL and SHA-256 of the exact source artifact.
7. Documented quality, deduplication and source-disjoint train/validation/test plan.

The machine-readable corpus manifest must retain the exact source release/version, HTTPS source and rights-evidence URLs, attribution, language, split and SHA-256, plus explicit review attestations: `rights_review_status=approved`, `model_training_permission=allowed`, `commercial_use_permission=allowed`, `corpus_redistribution_permission=allowed` (required because the current corpus bundle is a GitHub Release asset in a public repository), `weight_distribution_review_status=approved`, `privacy_review_status=passed`, a named reviewer and an ISO review date. The pipeline rejects missing, pending or placeholder values. These are review attestations and do not replace examination of the underlying evidence; the reviewer must verify the full license and intended model/checkpoint distribution obligations.

## Exclusion and handling rules

- Keep all candidates quarantined until their exact components pass rights and privacy review.
- Exclude private conversations, credentials, personal/sensitive data, and unidentified third-party material.
- Treat scraped social-media/forum content as excluded unless a documented lawful basis, applicable platform terms, rights and privacy review explicitly permit the intended use.
- Do not combine source families under a single broad license assertion.
- Deduplicate before splitting; keep whole source/document families in exactly one split. Never train on validation or test.
- Maintain per-language counts, quality metrics and held-out evaluations. A multilingual aggregate score must not conceal poor Persian or low-resource-language performance.
- Do not download large corpora or start cloud GPU training until the selected data is approved and storage/compute costs and quotas are confirmed.

## Current decision

No candidate in this register is approved. The register authorizes investigation only. Persian and English are the initial model-development languages; regional and additional international languages remain staged expansion targets under `INTERNATIONALIZATION_ROADMAP.md`.
