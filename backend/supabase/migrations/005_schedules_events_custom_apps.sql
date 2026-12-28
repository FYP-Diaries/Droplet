-- =====================================================================
-- Droplet 005: schedules, run triggers, AI usage, custom apps, 12 apps
--
-- Run once in the Supabase SQL editor, after 001 to 004. Safe to run
-- again: every statement checks whether its change is already there.
--
-- 1. app_connections: any sign-in provider from the connector registry
--    may be stored. The fixed list of 6 providers is dropped; the backend
--    checks the provider against the registry instead (no hardcoded app
--    list). Adds updated_at, set on every token refresh.
-- 2. execution_logs: what started a run (manual, schedule, event, app),
--    the trigger's fields, and the AI Agent calls it made (D-15).
-- 3. schedules: one row per switched-on scheduled workflow (D-18).
-- 4. custom_apps: a department portal connected by a user, with its
--    actions, encrypted secrets, and its private event address + secret.
-- 5. RLS and grants for the new tables, as in 004.
-- =====================================================================

begin;

-- ---------------------------------------------------------------------
-- 1. Any registered app in app_connections
-- ---------------------------------------------------------------------
alter table public.app_connections
  drop constraint if exists app_connections_provider_check;
alter table public.app_connections
  add constraint app_connections_provider_format
  check (provider ~ '^[a-z][a-z0-9_]{1,40}$') not valid;
alter table public.app_connections validate constraint app_connections_provider_format;

-- provider is the sign-in provider (google, microsoft, slack, notion,
-- discord, trello, github, custom), not the app: one Google row covers
-- Gmail, Calendar, Drive, Sheets, Docs and Classroom.
alter table public.app_connections
  add column if not exists updated_at timestamptz not null default now();

drop trigger if exists app_connections_touch_updated_at on public.app_connections;
create trigger app_connections_touch_updated_at
  before update on public.app_connections
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------
-- 2. Run triggers and AI usage
-- ---------------------------------------------------------------------
alter table public.execution_logs
  add column if not exists trigger_data jsonb not null default '{}'::jsonb,
  add column if not exists ai_calls     integer not null default 0;

alter table public.execution_logs
  drop constraint if exists execution_logs_trigger_type_check;
alter table public.execution_logs
  add constraint execution_logs_trigger_type_check
  check (trigger_type in ('manual', 'schedule', 'event', 'app'));

alter table public.execution_logs
  drop constraint if exists execution_logs_ai_calls_check;
alter table public.execution_logs
  add constraint execution_logs_ai_calls_check check (ai_calls >= 0);

-- ---------------------------------------------------------------------
-- 3. schedules: written only by the backend (Activate / Deactivate and
--    the scheduler). Users may read their own, to show "next run".
-- ---------------------------------------------------------------------
create table if not exists public.schedules (
  workflow_id  uuid primary key references public.workflows (workflow_id) on delete cascade,
  user_id      uuid not null references auth.users (id) on delete cascade,
  timezone     text not null default 'UTC',
  next_run_at  timestamptz not null,
  last_run_at  timestamptz,
  created_at   timestamptz not null default now()
);

-- The scheduler looks for due rows every 30 seconds.
create index if not exists schedules_due_idx on public.schedules (next_run_at);
create index if not exists schedules_user_idx on public.schedules (user_id);

-- ---------------------------------------------------------------------
-- 4. custom_apps: a portal or in-house system a user connects by hand.
--    definition holds the base address, sign-in type and the actions
--    (method, path, inputs, outputs), imported from OpenAPI or added by
--    hand. Secrets (API key, token, password, OAuth client secret and
--    tokens) are encrypted by the backend and never readable from the
--    browser. The portal starts workflows by posting to
--    /api/events/{event_token}, signed with the event secret; only its
--    SHA-256 hash is stored.
-- ---------------------------------------------------------------------
create table if not exists public.custom_apps (
  custom_app_id      uuid primary key default gen_random_uuid(),
  user_id            uuid not null references auth.users (id) on delete cascade,
  name               text not null check (char_length(name) between 1 and 80),
  base_url           text not null check (base_url ~ '^https://'),
  auth_type          text not null default 'api_key' check (auth_type in (
                       'none', 'api_key', 'bearer', 'basic', 'oauth2')),
  definition         jsonb not null default '{}'::jsonb,
  encrypted_secrets  text,
  event_token        text not null unique default replace(gen_random_uuid()::text, '-', ''),
  event_secret_hash  text,
  status             text not null default 'connected'
                       check (status in ('connected', 'failing', 'disconnected')),
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now(),
  constraint custom_apps_definition_is_object check (jsonb_typeof(definition) = 'object')
);

create index if not exists custom_apps_user_idx on public.custom_apps (user_id);

drop trigger if exists custom_apps_touch_updated_at on public.custom_apps;
create trigger custom_apps_touch_updated_at
  before update on public.custom_apps
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------
-- 5. Row Level Security and grants (same pattern as 004)
-- ---------------------------------------------------------------------
alter table public.schedules   enable row level security;
alter table public.custom_apps enable row level security;

drop policy if exists schedules_read_own on public.schedules;
create policy schedules_read_own on public.schedules
  for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists custom_apps_read_own on public.custom_apps;
create policy custom_apps_read_own on public.custom_apps
  for select to authenticated
  using (user_id = (select auth.uid()));

revoke all on public.schedules, public.custom_apps from anon, authenticated;

grant select on public.schedules to authenticated;
grant select (updated_at) on public.app_connections to authenticated;

-- Never the secret columns.
grant select (custom_app_id, user_id, name, base_url, auth_type, definition,
              event_token, status, created_at, updated_at)
  on public.custom_apps to authenticated;

grant select, insert, update, delete
  on public.schedules, public.custom_apps
  to service_role;

commit;
