-- ALPHA AI VIP cloud persistence. Apply in the Supabase SQL Editor.
-- Service-role credentials are server-only and must never ship in client apps.
create table if not exists public.alpha_chat_messages (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null check (length(content) between 1 and 64000),
  created_at timestamptz not null default now()
);
create index if not exists alpha_chat_messages_user_created_idx
  on public.alpha_chat_messages (user_id, created_at desc);

create table if not exists public.alpha_memories (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  content text not null check (length(content) between 1 and 8000),
  category text not null default 'general',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists alpha_memories_user_updated_idx
  on public.alpha_memories (user_id, updated_at desc);

alter table public.alpha_chat_messages enable row level security;
alter table public.alpha_memories enable row level security;

drop policy if exists "users read own alpha chat" on public.alpha_chat_messages;
create policy "users read own alpha chat" on public.alpha_chat_messages
  for select to authenticated using (auth.uid() = user_id);
drop policy if exists "users read own alpha memories" on public.alpha_memories;
create policy "users read own alpha memories" on public.alpha_memories
  for select to authenticated using (auth.uid() = user_id);

-- No anon/authenticated write policy: writes are server-side only.
