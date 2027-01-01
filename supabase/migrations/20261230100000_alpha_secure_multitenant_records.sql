-- ALPHA tenant isolation and encrypted-payload storage.
-- Applied to the ALPHAAl-NEW Supabase project on 2026-12-30.
-- Payload encryption must be performed by the trusted application using AES-256-GCM.
-- No encryption key is stored in PostgreSQL or in this migration.

create table public.alpha_secure_records (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    record_type text not null check (
        record_type in ('memory', 'conversation', 'note', 'file_metadata')
    ),
    ciphertext bytea not null check (octet_length(ciphertext) > 0),
    nonce bytea not null check (octet_length(nonce) = 12),
    key_version integer not null check (key_version > 0),
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

comment on table public.alpha_secure_records is
'ALPHA encrypted records. Application must encrypt payload with AES-256-GCM; database stores ciphertext and nonce only.';
comment on column public.alpha_secure_records.ciphertext is
'AES-256-GCM ciphertext including authentication tag; plaintext must never be stored here.';
comment on column public.alpha_secure_records.nonce is
'Unique 96-bit nonce for each encryption under a given key.';

create index alpha_secure_records_user_type_created_idx
    on public.alpha_secure_records (user_id, record_type, created_at desc);
create index alpha_secure_records_user_updated_idx
    on public.alpha_secure_records (user_id, updated_at desc);

alter table public.alpha_secure_records enable row level security;
alter table public.alpha_secure_records force row level security;

revoke all on public.alpha_secure_records from anon;
grant select, insert, update, delete on public.alpha_secure_records to authenticated;
grant all on public.alpha_secure_records to service_role;

create policy alpha_secure_records_owner_all
on public.alpha_secure_records
for all
to authenticated
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

create policy alpha_conversations_owner_update
on public.alpha_conversations
for update
to authenticated
using (owner_id = (select auth.uid())::text)
with check (owner_id = (select auth.uid())::text);

create index if not exists alpha_conversations_owner_created_idx
    on public.alpha_conversations (owner_id, created_at desc);
create index if not exists alpha_memory_owner_updated_idx
    on public.alpha_memory (owner_id, updated_at desc);
