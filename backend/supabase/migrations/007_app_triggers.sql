-- 007: workflows that start by themselves when something happens in an app
-- (new email, new row, event starts soon). One row per switched-on workflow.
-- Safe to run more than once. Run after 006.

begin;

create table if not exists public.app_triggers (
  workflow_id    uuid primary key references public.workflows (workflow_id) on delete cascade,
  user_id        uuid not null references auth.users (id) on delete cascade,
  provider       text not null,
  trigger_name   text not null,
  -- the start step's form and account when `since` was recorded; a change starts afresh
  watching       jsonb not null default '{}'::jsonb,
  -- where the last check stopped; written and read by the app's own code
  since          jsonb not null default '{}'::jsonb,
  next_check_at  timestamptz not null default now(),
  last_check_at  timestamptz,
  last_error     text,
  created_at     timestamptz not null default now()
);

create index if not exists app_triggers_due_idx on public.app_triggers (next_check_at);
create index if not exists app_triggers_user_idx on public.app_triggers (user_id);

alter table public.app_triggers enable row level security;

drop policy if exists app_triggers_read_own on public.app_triggers;
create policy app_triggers_read_own on public.app_triggers
  for select to authenticated
  using (user_id = (select auth.uid()));

revoke all on public.app_triggers from anon, authenticated;

-- `since` stays on the server: the browser has no use for it.
grant select (workflow_id, user_id, provider, trigger_name, next_check_at, last_check_at, last_error, created_at)
  on public.app_triggers to authenticated;

grant select, insert, update, delete on public.app_triggers to service_role;

commit;
