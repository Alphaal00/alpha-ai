# ALPHA AI — online-first development

ALPHA AI is being developed as an online-only AI platform. The active VIP
architecture uses the ALPHA-native language model runtime on a hosted inference
server and Supabase Postgres for cloud conversation history and memory.

## Runtime architecture
- Chat responses are generated only by ALPHA-native ALPHA-LM weights hosted
  on the backend. There is no local rule-based or offline inference fallback.
- Conversation history and user memories are stored in Supabase cloud tables.
- Authentication remains Supabase Auth.
- The backend uses HTTPS and keeps privileged Supabase credentials server-side.
- Android, iOS and desktop clients are online clients; they do not provide an
  offline AI inference mode.

## Required backend configuration
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY` or `SUPABASE_PUBLISHABLE_KEY` for Supabase Auth
- `SUPABASE_SERVICE_ROLE_KEY` for server-only cloud conversation/memory access
- `ALPHA_MODEL_CHECKPOINT` pointing to the trained ALPHA-owned model checkpoint
- Existing owner/authentication configuration required by `auth_service.py`

Never expose `SUPABASE_SERVICE_ROLE_KEY` or model-host credentials in client
apps or source-controlled files.

## Supabase migration
Before enabling cloud chat and memory, apply:
`supabase/migrations/20261231_alpha_vip_cloud_memory.sql`
in the Supabase SQL Editor. The migration creates user-scoped conversation
and memory tables and enables row-level security.

## Model readiness
The API must remain degraded until a valid ALPHA-native checkpoint is deployed
and loaded. A runtime implementation is not proof that the model has completed
training or passed quality evaluation. Training provenance, held-out tests,
security checks, load tests and production deployment verification are still
required before a VIP release claim.

## Remaining infrastructure work
SQLite is no longer used for chat history or AI memory. The existing
authentication rate-limit subsystem still has a temporary SQLite dependency;
moving that subsystem to managed cloud rate limiting is still required for
complete removal of local server persistence.

See `README_VIP_ONLINE.md` for the online-only architecture and deployment
requirements.
