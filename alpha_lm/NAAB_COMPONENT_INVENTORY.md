# Naab Component-Source Inventory — ALPHA-LM

**Status: REVIEW REQUIRED — NO COMPONENT IS APPROVED FOR TRAINING**

This is a starting register based on the public Naab dataset description. It is not a complete provenance audit, legal opinion, or permission to train. Each component must be traced to its exact upstream dataset/version, provider, license text, terms, and collection method before approval.

Primary dataset record: https://huggingface.co/datasets/SLPL/naab  
Associated paper: https://arxiv.org/abs/2208.13486

## Source register

| Reported component/source family | Current status | Required evidence before use | Handling |
|---|---|---|---|
| Common Crawl-derived text | pending | Exact crawl snapshot, extraction pipeline, applicable terms, source-level rights analysis, personal-data screening | Quarantine |
| MirasText | pending | Exact release/version, upstream license and terms, attribution, provenance and privacy review | Quarantine |
| W2C | pending | Exact release/version, upstream license and terms, provenance and privacy review | Quarantine |
| Persian Wikipedia | pending | Exact dump date, applicable license, attribution/share-alike obligations, compliance plan | Quarantine |
| Leipzig Corpora Collection | pending | Exact corpus/version, license/terms, provenance and privacy review | Quarantine |
| VOA Persian | pending | Exact source URLs/releases, copyright and reuse terms, attribution requirements | Quarantine |
| Persian poems / literary text | pending | Work-level public-domain or permission evidence, author/publication details, edition provenance | Quarantine |
| TEP | pending | Exact release/version, license, permitted commercial/model-training use, attribution and provenance | Quarantine |
| LSCP | pending | Exact release/version, license, permitted commercial/model-training use, attribution and provenance | Quarantine |
| Telegram / social-media material | blocked pending enhanced review | Lawful collection basis, platform terms, consent/rights where required, personal/sensitive-data screening and removal process | Exclude by default |
| Third-party / AGP-contributed material | pending | Contributor authority, item-level provenance, written rights evidence, license and privacy review | Quarantine |
| Other or unidentified components | blocked | Exact source identification and complete evidence package | Exclude |

## Approval requirements

A source may move to approved only after a named reviewer records all of the following in the machine-readable source manifest:

- Exact upstream source and immutable version/release identifier.
- Direct HTTPS link to applicable license/permission and terms, plus archived evidence where appropriate.
- Explicit confirmation that redistribution, modification, and machine-learning training are permitted for ALPHA's intended deployment, including commercial use if applicable.
- Attribution, notice, share-alike, and other downstream obligations with a compliance plan.
- Documented privacy review, including personal/sensitive data screening, lawful basis where applicable, minimization, exclusion/removal procedure, retention, and deletion process.
- Reviewer identity and review date.
- SHA-256 for the exact source artifact used.

The manifest fields `rights_review_status=approved` and `privacy_review_status=passed` are reviewer attestations, not automatic legal verification. Do not approve based only on a dataset-card license label or a broad allowlist.

## Dataset-level cautions

- The public dataset description reports a large corpus with mixed source families. The upstream train/test split is not assumed to satisfy ALPHA's source-disjoint train/validation/test policy.
- Do not use the upstream test split for training. Create ALPHA's own source-disjoint splits only after provenance review and deduplication.
- Treat Telegram/social-media and unidentified third-party material as excluded unless enhanced rights and privacy review establishes a lawful, documented basis.
- Do not download the full corpus or start training while any included source remains pending or blocked.
- Do not commit raw corpus data, credentials, personal data, or model checkpoints to ordinary Git history. Select an approved storage route and verify quotas/costs before large transfers.

## Current decision

**No Naab component is approved by this inventory.** The user's approval authorizes continued source investigation and corpus planning only. Actual corpus preparation and GPU training remain gated on documented source-by-source approval, privacy clearance, split validation, and an adequate storage/compute plan.
