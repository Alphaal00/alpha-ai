# ALPHA secure multi-tenant storage

## Implemented

- Supabase table `public.alpha_secure_records` stores only ciphertext, 96-bit AES-GCM nonce, key version, owner UUID and non-sensitive metadata.
- Row Level Security is enabled and forced. Authenticated users can access only rows whose `user_id` equals `auth.uid()`; anonymous access is revoked.
- Conversation update policy and owner/time indexes are installed.
- `alpha_crypto.py` provides AES-256-GCM application-layer encryption. The authenticated data binds every record to its tenant, record type and key version.
- Versioned keyrings support decrypting older records during rotation. Missing or invalid keys fail closed.

## Deployment secrets

Set these only in the trusted backend secret manager (for example Railway Variables), never in the Android/iOS/web client or Git:

- `ALPHA_ENCRYPTION_KEYS`: JSON object mapping positive key versions to base64-encoded 32-byte random keys, e.g. `{"1":"<base64-32-byte-key>"}`.
- `ALPHA_ENCRYPTION_ACTIVE_VERSION`: the active key version, e.g. `1`.

Generate each key with a cryptographically secure random generator. Keep an offline, access-controlled backup. Never reuse an AES-GCM nonce with the same key. Rotate by adding a new version, switching the active version, and retaining old versions until all old records are re-encrypted.

## Encrypted API

The backend exposes these endpoints after deployment and key configuration:

- `GET /secure-memory` — list and decrypt only the signed-in user's encrypted memory.
- `POST /secure-memory` — encrypt and store a memory item.
- `DELETE /secure-memory/{id}` — delete one of that user's encrypted memory items.
- `DELETE /secure-memory` — delete all encrypted memory items for that user.

All calls require the user's Supabase access token. The API uses the publishable/anon key plus that user's token, not a service-role key; Postgres RLS enforces tenant ownership.

## Important boundaries

- The encryption module is a tested primitive; it is not yet wired into every legacy SQLite or Supabase read/write path. Do not claim existing plaintext records have been encrypted.
- The legacy `alpha_memory` and `alpha_conversations` tables still contain their existing plaintext schema. A data migration must export, encrypt, verify, then atomically replace or retire legacy rows with a tested rollback plan.
- The new secure table is currently empty. No production user records have been migrated into it.
- Supabase is currently a single-region project. This schema does not prove billion-user capacity. That requires sharding/partitioning, queues, object storage, multi-region design, KMS/HSM, and load tests.
