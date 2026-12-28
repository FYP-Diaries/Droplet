-- =====================================================================
-- Droplet: upgrade the EXISTING Supabase schema to Data Model v1
--
-- Use this file instead of 001_data_model_v1.sql when your project
-- already has the earlier tables (profiles, workflows, nodes,
-- app_connections, execution_logs, templates).
-- Paste the whole file into the Supabase SQL Editor and run it once.
-- It runs as one transaction: if any line fails, nothing changes.
--
-- Part A changes the existing tables. Part B is identical to
-- 001_data_model_v1.sql; on existing tables its CREATE TABLE lines are
-- skipped and it adds the triggers, indexes, security rules and the
-- save/load functions.
-- =====================================================================

begin;

-- ---------------------------------------------------------------------
-- A1. profiles: add timezone; delete the profile when the login is deleted
-- ---------------------------------------------------------------------
alter table public.profiles
  add column if not exists timezone text not null default 'UTC';

alter table public.profiles drop constraint if exists profiles_user_id_fkey;
alter table public.profiles
  add constraint profiles_user_id_fkey
  foreign key (user_id) references auth.users (id) on delete cascade;

-- ---------------------------------------------------------------------
-- A2. workflows: template link, version, "on only when valid" rule;
--     deleting a user deletes their workflows
-- ---------------------------------------------------------------------
alter table public.workflows
  add column if not exists source_template_id text,
  add column if not exists version integer not null default 1;

-- An old row could be on while invalid; switch those off first.
update public.workflows set is_active = false where is_active and not is_valid;

alter table public.workflows drop constraint if exists workflows_active_requires_valid;
alter table public.workflows
  add constraint workflows_active_requires_valid check (not is_active or is_valid);
alter table public.workflows drop constraint if exists workflows_edges_is_array;
alter table public.workflows
  add constraint workflows_edges_is_array check (jsonb_typeof(edges) = 'array');

alter table public.workflows drop constraint if exists workflows_user_id_fkey;
alter table public.workflows
  add constraint workflows_user_id_fkey
  foreign key (user_id) references public.profiles (user_id) on delete cascade;

-- ---------------------------------------------------------------------
-- A3. app_connections: several accounts per app with one default,
--     one row per Google product, no tokens kept after disconnect
-- ---------------------------------------------------------------------
alter table public.app_connections
  add column if not exists external_account_id text,
  add column if not exists is_default boolean not null default false,
  add column if not exists scopes jsonb not null default '[]'::jsonb;

-- Disconnected accounts keep the row but not the tokens.
alter table public.app_connections alter column encrypted_access_token drop not null;

-- The old code saved Google as ONE "google" row covering Gmail, Calendar,
-- Drive and Sheets. Data Model v1 needs one row per product, so those
-- rows cannot be kept: steps using them are unlinked, then the rows are
-- deleted. Reconnect Google after the new sign-in flow is built.
update public.nodes set connection_id = null
 where connection_id in (
   select connection_id from public.app_connections
    where provider not in ('slack', 'notion', 'gmail', 'google_calendar',
                           'google_drive', 'google_sheets'));
delete from public.app_connections
 where provider not in ('slack', 'notion', 'gmail', 'google_calendar',
                        'google_drive', 'google_sheets');

update public.app_connections
   set encrypted_access_token = null, encrypted_refresh_token = null
 where status = 'disconnected';

-- The old code allowed one account per app; make that account the default.
update public.app_connections c
   set is_default = true
 where c.status <> 'disconnected'
   and c.connection_id = (
     select c2.connection_id from public.app_connections c2
      where c2.user_id = c.user_id and c2.provider = c.provider
        and c2.status <> 'disconnected'
      order by c2.created_at desc limit 1);

-- Remove the old one-account-per-app rule if it was added in the dashboard.
alter table public.app_connections drop constraint if exists app_connections_user_id_provider_key;
drop index if exists public.app_connections_user_id_provider_key;

alter table public.app_connections drop constraint if exists app_connections_provider_check;
alter table public.app_connections
  add constraint app_connections_provider_check check (provider in (
    'slack', 'notion', 'gmail', 'google_calendar', 'google_drive', 'google_sheets'));
alter table public.app_connections drop constraint if exists app_connections_disconnected_has_no_tokens;
alter table public.app_connections
  add constraint app_connections_disconnected_has_no_tokens check (
    status <> 'disconnected'
    or (encrypted_access_token is null and encrypted_refresh_token is null));

alter table public.app_connections drop constraint if exists app_connections_user_id_fkey;
alter table public.app_connections
  add constraint app_connections_user_id_fkey
  foreign key (user_id) references public.profiles (user_id) on delete cascade;

-- ---------------------------------------------------------------------
-- A4. nodes: deleting a workflow deletes its nodes; removing an account
--     sets the step back to "use the default account"
-- ---------------------------------------------------------------------
alter table public.nodes drop constraint if exists nodes_workflow_id_fkey;
alter table public.nodes
  add constraint nodes_workflow_id_fkey
  foreign key (workflow_id) references public.workflows (workflow_id) on delete cascade;

alter table public.nodes drop constraint if exists nodes_connection_id_fkey;
alter table public.nodes
  add constraint nodes_connection_id_fkey
  foreign key (connection_id) references public.app_connections (connection_id) on delete set null;

alter table public.nodes drop constraint if exists nodes_config_is_object;
alter table public.nodes
  add constraint nodes_config_is_object check (jsonb_typeof(config) = 'object');

-- ---------------------------------------------------------------------
-- A5. execution_logs: queue fields, all six run states, the graph the
--     run used, and history that can outlive a deleted workflow
-- ---------------------------------------------------------------------
alter table public.execution_logs
  add column if not exists workflow_title  text not null default '',
  add column if not exists trigger_node_id text,
  add column if not exists error_category  text,
  add column if not exists graph_snapshot  jsonb not null default '{}'::jsonb,
  add column if not exists queued_at       timestamptz;

-- Existing runs: they were queued when they started.
update public.execution_logs set queued_at = started_at where queued_at is null;
alter table public.execution_logs alter column queued_at set default now();
alter table public.execution_logs alter column queued_at set not null;

update public.execution_logs l
   set workflow_title = w.title
  from public.workflows w
 where w.workflow_id = l.workflow_id and l.workflow_title = '';

-- A queued run has not started yet.
alter table public.execution_logs alter column started_at drop not null;
alter table public.execution_logs alter column started_at drop default;

alter table public.execution_logs drop constraint if exists execution_logs_status_check;
alter table public.execution_logs
  add constraint execution_logs_status_check check (status in (
    'queued', 'running', 'success', 'failed', 'cancelled', 'timed_out'));

-- "Delete workflow, keep its history": the run stays, its link is cleared.
alter table public.execution_logs alter column workflow_id drop not null;
alter table public.execution_logs drop constraint if exists execution_logs_workflow_id_fkey;
alter table public.execution_logs
  add constraint execution_logs_workflow_id_fkey
  foreign key (workflow_id) references public.workflows (workflow_id) on delete set null;

alter table public.execution_logs drop constraint if exists execution_logs_user_id_fkey;
alter table public.execution_logs
  add constraint execution_logs_user_id_fkey
  foreign key (user_id) references public.profiles (user_id) on delete cascade;

-- ---------------------------------------------------------------------
-- A6. templates table: left unchanged on purpose (see the note in chat).
-- Baseline v1 keeps templates as a JSON file in the repo, not a table.
-- ---------------------------------------------------------------------

-- =====================================================================
-- Part B: same as 001_data_model_v1.sql
-- =====================================================================
create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------
-- Shared helper: keep updated_at current on every UPDATE
-- ---------------------------------------------------------------------
create or replace function public.touch_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

-- ---------------------------------------------------------------------
-- profiles: one row per user, created automatically at sign-up
-- ---------------------------------------------------------------------
create table if not exists public.profiles (
  user_id     uuid primary key references auth.users (id) on delete cascade,
  email       text,
  full_name   text,
  timezone    text not null default 'UTC',
  created_at  timestamptz not null default now()
);

-- When Supabase Auth creates a user, create the matching profile row.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (user_id, email, full_name)
  values (
    new.id,
    new.email,
    coalesce(new.raw_user_meta_data ->> 'full_name', '')
  )
  on conflict (user_id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------------------------------------------------------------------
-- workflows: one document per automation. Edges live here as JSON.
-- edges item: {id, source, target, sourceHandle, targetHandle}
--   sourceHandle is the "from output": main | true | false | each | done
-- ---------------------------------------------------------------------
create table if not exists public.workflows (
  workflow_id         uuid primary key default gen_random_uuid(),
  user_id             uuid not null references auth.users (id) on delete cascade,
  title               text not null default 'Untitled automation',
  description         text,
  is_valid            boolean not null default false,
  is_active           boolean not null default false,
  source_template_id  text,
  version             integer not null default 1,
  edges               jsonb not null default '[]'::jsonb,
  created_at          timestamptz not null default now(),
  updated_at          timestamptz not null default now(),
  -- Rule: a workflow can only be switched on when it is valid.
  constraint workflows_active_requires_valid check (not is_active or is_valid),
  constraint workflows_edges_is_array check (jsonb_typeof(edges) = 'array')
);

create index if not exists workflows_user_updated_idx
  on public.workflows (user_id, updated_at desc);

drop trigger if exists workflows_touch_updated_at on public.workflows;
create trigger workflows_touch_updated_at
  before update on public.workflows
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------
-- app_connections: one row per connected app account.
-- Several accounts per app are allowed; at most one is the default.
-- Tokens are stored encrypted by the backend and never readable from
-- the browser (see grants below).
-- ---------------------------------------------------------------------
create table if not exists public.app_connections (
  connection_id            uuid primary key default gen_random_uuid(),
  user_id                  uuid not null references auth.users (id) on delete cascade,
  provider                 text not null check (provider in (
                             'slack', 'notion', 'gmail', 'google_calendar',
                             'google_drive', 'google_sheets')),
  account_label            text,
  external_account_id      text,
  is_default               boolean not null default false,
  status                   text not null default 'connected'
                             check (status in ('connected', 'expired', 'disconnected')),
  encrypted_access_token   text,
  encrypted_refresh_token  text,
  expires_at               timestamptz,
  scopes                   jsonb not null default '[]'::jsonb,
  created_at               timestamptz not null default now(),
  -- Rule: a disconnected account keeps its row but loses its tokens.
  constraint app_connections_disconnected_has_no_tokens check (
    status <> 'disconnected'
    or (encrypted_access_token is null and encrypted_refresh_token is null)
  )
);

-- Rule: one default connection per user and app.
create unique index if not exists app_connections_one_default_idx
  on public.app_connections (user_id, provider)
  where is_default;

create index if not exists app_connections_user_idx
  on public.app_connections (user_id, provider);

-- ---------------------------------------------------------------------
-- nodes: one row per node on the canvas. config is the node's form
-- document (form values, chip references, trigger/retry settings).
-- ---------------------------------------------------------------------
create table if not exists public.nodes (
  workflow_id    uuid not null references public.workflows (workflow_id) on delete cascade,
  node_id        text not null,
  node_type      text not null check (node_type in (
                   'trigger', 'action', 'ai_agent', 'condition', 'loop')),
  provider       text,
  action_name    text,
  -- empty = use the user's default account for this app
  connection_id  uuid references public.app_connections (connection_id) on delete set null,
  is_valid       boolean not null default false,
  position       jsonb not null default '{"x": 0, "y": 0}'::jsonb,
  config         jsonb not null default '{}'::jsonb,
  primary key (workflow_id, node_id),
  constraint nodes_config_is_object check (jsonb_typeof(config) = 'object')
);

-- ---------------------------------------------------------------------
-- execution_logs: one row per run. graph_snapshot is the exact version
-- the run used; node_results is the per-node outcome list:
--   {node_id, status, attempts, duration_ms, input, output,
--    error_category, message}
-- workflow_id is set to null when a workflow is deleted but the user
-- chose to keep its history (workflow_title keeps it readable).
-- ---------------------------------------------------------------------
create table if not exists public.execution_logs (
  log_id           uuid primary key default gen_random_uuid(),
  workflow_id      uuid references public.workflows (workflow_id) on delete set null,
  workflow_title   text not null default '',
  user_id          uuid not null references auth.users (id) on delete cascade,
  status           text not null default 'queued' check (status in (
                     'queued', 'running', 'success', 'failed', 'cancelled', 'timed_out')),
  trigger_type     text not null default 'manual',
  trigger_node_id  text,
  duration_ms      integer,
  error_category   text,
  error_summary    text,
  graph_snapshot   jsonb not null default '{}'::jsonb,
  node_results     jsonb not null default '[]'::jsonb,
  queued_at        timestamptz not null default now(),
  started_at       timestamptz,
  finished_at      timestamptz
);

create index if not exists execution_logs_workflow_idx
  on public.execution_logs (workflow_id, queued_at desc);
-- Used to count today's runs for the daily limit (15 while testing).
create index if not exists execution_logs_user_day_idx
  on public.execution_logs (user_id, queued_at desc);
-- The runs table is the queue: the worker picks the oldest queued run.
create index if not exists execution_logs_queue_idx
  on public.execution_logs (queued_at) where status = 'queued';

-- =====================================================================
-- Row Level Security: each user sees only their own rows.
-- The backend also filters by the logged-in user. The run worker uses
-- the service-role key, which bypasses RLS, and filters by user itself.
-- =====================================================================
alter table public.profiles        enable row level security;
alter table public.workflows       enable row level security;
alter table public.nodes           enable row level security;
alter table public.app_connections enable row level security;
alter table public.execution_logs  enable row level security;

drop policy if exists profiles_own on public.profiles;
create policy profiles_own on public.profiles
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());

drop policy if exists workflows_own on public.workflows;
create policy workflows_own on public.workflows
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());

drop policy if exists nodes_own on public.nodes;
create policy nodes_own on public.nodes
  for all to authenticated
  using (exists (select 1 from public.workflows w
                 where w.workflow_id = nodes.workflow_id and w.user_id = auth.uid()))
  with check (exists (select 1 from public.workflows w
                      where w.workflow_id = nodes.workflow_id and w.user_id = auth.uid()));

-- Users may read their own connections (without tokens) and their own
-- runs. Writing connections and runs is done only by the backend.
drop policy if exists app_connections_read_own on public.app_connections;
create policy app_connections_read_own on public.app_connections
  for select to authenticated
  using (user_id = auth.uid());

drop policy if exists execution_logs_read_own on public.execution_logs;
create policy execution_logs_read_own on public.execution_logs
  for select to authenticated
  using (user_id = auth.uid());

-- Token columns are never readable with a user's login, only by the backend.
revoke all on public.app_connections from anon, authenticated;
grant select (connection_id, user_id, provider, account_label, external_account_id,
              is_default, status, expires_at, scopes, created_at)
  on public.app_connections to authenticated;

revoke all on public.execution_logs from anon;
grant select on public.execution_logs to authenticated;

revoke all on public.profiles, public.workflows, public.nodes from anon;
grant select, insert, update, delete on public.profiles, public.workflows, public.nodes to authenticated;

-- =====================================================================
-- Atomic save (fixes the "delete then re-insert in separate calls" gap)
--
-- save_workflow writes the workflow row, its nodes and its edges in ONE
-- transaction: either everything is saved or nothing is.
--
-- It also applies the validity rule: if any node, wire or setting
-- changed, is_valid and is_active are reset to false and version is
-- bumped. Moving a node (position only) changes nothing but position.
-- Saving never blocks: an invalid graph is still saved.
--
-- p_workflow_id null = create a new workflow.
-- Runs with the caller's rights, so RLS still applies.
-- =====================================================================

-- The part of a node that counts as "content" (everything but position
-- and the computed is_valid flag).
create or replace function public.node_fingerprint(n jsonb)
returns jsonb
language sql
immutable
as $$
  select jsonb_build_object(
    'node_id',       n ->> 'node_id',
    'node_type',     n ->> 'node_type',
    'provider',      nullif(n ->> 'provider', ''),
    'action_name',   nullif(n ->> 'action_name', ''),
    'connection_id', nullif(n ->> 'connection_id', ''),
    'config',        coalesce(n -> 'config', '{}'::jsonb)
  );
$$;

create or replace function public.graph_fingerprint(p_nodes jsonb, p_edges jsonb)
returns jsonb
language sql
immutable
as $$
  select jsonb_build_object(
    'nodes', coalesce((
      select jsonb_agg(public.node_fingerprint(n) order by n ->> 'node_id')
      from jsonb_array_elements(coalesce(p_nodes, '[]'::jsonb)) n
    ), '[]'::jsonb),
    'edges', coalesce((
      select jsonb_agg(
               jsonb_build_object(
                 'source', e ->> 'source',
                 'target', e ->> 'target',
                 'sourceHandle', coalesce(nullif(e ->> 'sourceHandle', ''), 'main'))
               order by e ->> 'source', e ->> 'target', e ->> 'sourceHandle')
      from jsonb_array_elements(coalesce(p_edges, '[]'::jsonb)) e
    ), '[]'::jsonb)
  );
$$;

create or replace function public.save_workflow(
  p_workflow_id        uuid,
  p_title              text,
  p_description        text,
  p_nodes              jsonb,
  p_edges              jsonb,
  p_source_template_id text default null
)
returns jsonb
language plpgsql
security invoker
set search_path = public
as $$
declare
  v_user_id   uuid := auth.uid();
  v_wf        public.workflows;
  v_old_nodes jsonb;
  v_changed   boolean;
begin
  if v_user_id is null then
    raise exception 'not_authenticated' using errcode = '28000';
  end if;
  if jsonb_typeof(coalesce(p_nodes, '[]'::jsonb)) <> 'array'
     or jsonb_typeof(coalesce(p_edges, '[]'::jsonb)) <> 'array' then
    raise exception 'nodes_and_edges_must_be_lists' using errcode = '22023';
  end if;

  if p_workflow_id is null then
    insert into public.workflows (user_id, title, description, source_template_id, edges)
    values (v_user_id,
            coalesce(nullif(trim(p_title), ''), 'Untitled automation'),
            p_description,
            p_source_template_id,
            coalesce(p_edges, '[]'::jsonb))
    returning * into v_wf;
  else
    -- Lock the row so two saves of the same workflow cannot interleave.
    select * into v_wf
    from public.workflows
    where workflow_id = p_workflow_id and user_id = v_user_id
    for update;

    if not found then
      raise exception 'workflow_not_found' using errcode = 'P0002';
    end if;

    select coalesce(jsonb_agg(to_jsonb(n)), '[]'::jsonb) into v_old_nodes
    from public.nodes n
    where n.workflow_id = v_wf.workflow_id;

    v_changed := public.graph_fingerprint(v_old_nodes, v_wf.edges)
                 is distinct from public.graph_fingerprint(p_nodes, p_edges);

    update public.workflows
       set title       = coalesce(nullif(trim(p_title), ''), title),
           description = p_description,
           edges       = coalesce(p_edges, '[]'::jsonb),
           version     = version + case when v_changed then 1 else 0 end,
           is_valid    = case when v_changed then false else is_valid end,
           is_active   = case when v_changed then false else is_active end
     where workflow_id = v_wf.workflow_id
    returning * into v_wf;

    delete from public.nodes where workflow_id = v_wf.workflow_id;
  end if;

  insert into public.nodes
    (workflow_id, node_id, node_type, provider, action_name, connection_id,
     is_valid, position, config)
  select v_wf.workflow_id,
         n ->> 'node_id',
         n ->> 'node_type',
         nullif(n ->> 'provider', ''),
         nullif(n ->> 'action_name', ''),
         nullif(n ->> 'connection_id', '')::uuid,
         coalesce((n ->> 'is_valid')::boolean, false),
         coalesce(n -> 'position', '{"x": 0, "y": 0}'::jsonb),
         coalesce(n -> 'config', '{}'::jsonb)
  from jsonb_array_elements(coalesce(p_nodes, '[]'::jsonb)) n;

  return public.load_workflow(v_wf.workflow_id);
end;
$$;

-- Load a workflow and its nodes as one document.
create or replace function public.load_workflow(p_workflow_id uuid)
returns jsonb
language sql
stable
security invoker
set search_path = public
as $$
  select to_jsonb(w) || jsonb_build_object(
    'nodes', coalesce((
      select jsonb_agg(to_jsonb(n) - 'workflow_id' order by n.node_id)
      from public.nodes n
      where n.workflow_id = w.workflow_id
    ), '[]'::jsonb))
  from public.workflows w
  where w.workflow_id = p_workflow_id
    and w.user_id = auth.uid();
$$;

revoke all on function public.save_workflow(uuid, text, text, jsonb, jsonb, text) from public, anon;
revoke all on function public.load_workflow(uuid) from public, anon;
grant execute on function public.save_workflow(uuid, text, text, jsonb, jsonb, text) to authenticated;
grant execute on function public.load_workflow(uuid) to authenticated;

commit;
