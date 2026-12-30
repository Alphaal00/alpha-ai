-- ALPHA AI VIP cloud persistence. Apply in the Supabase SQL Editor.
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
  for select to authenticated using ((select auth.uid()) = user_id);
drop policy if exists "users read own alpha memories" on public.alpha_memories;
create policy "users read own alpha memories" on public.alpha_memories
  for select to authenticated using ((select auth.uid()) = user_id);
-- All writes/deletes are performed by the trusted backend service role.

-- Managed authentication rate limiting; no local SQLite persistence.
create table if not exists public.alpha_auth_rate_limits (
  fingerprint text not null,
  action text not null,
  window_start bigint not null,
  attempts integer not null check (attempts > 0),
  primary key (fingerprint, action)
);
alter table public.alpha_auth_rate_limits enable row level security;

create or replace function public.alpha_check_auth_rate_limit(
  p_fingerprint text,
  p_action text,
  p_window_start bigint,
  p_max_attempts integer
) returns boolean
language plpgsql
security invoker
set search_path = ''
as $$
declare
  allowed boolean := false;
begin
  insert into public.alpha_auth_rate_limits
    (fingerprint, action, window_start, attempts)
  values (p_fingerprint, p_action, p_window_start, 1)
  on conflict (fingerprint, action) do update
    set attempts = case
          when alpha_auth_rate_limits.window_start = excluded.window_start
          then alpha_auth_rate_limits.attempts + 1
          else 1
        end,
        window_start = excluded.window_start
    where alpha_auth_rate_limits.window_start <> p_window_start
       or alpha_auth_rate_limits.attempts < p_max_attempts
  returning true into allowed;
  return coalesce(allowed, false);
end;
$$;
revoke all on function public.alpha_check_auth_rate_limit(text, text, bigint, integer) from public;
grant execute on function public.alpha_check_auth_rate_limit(text, text, bigint, integer) to service_role;
