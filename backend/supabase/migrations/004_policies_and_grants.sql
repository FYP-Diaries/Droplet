-- =====================================================================
-- Droplet: clean up Row Level Security and Data API access
--
-- 1. Removes the older dashboard-made policies, so each table has exactly
--    one policy and nothing is applied to the "public" role (which
--    includes logged-out visitors).
-- 2. Grants table access per role. Since Supabase's 2026 change, tables
--    in "public" are not reachable through the Data API (supabase-py,
--    supabase-js, /rest/v1) unless each role is granted access; the
--    dashboard shows such tables as "API Disabled".
--
-- Who may do what after this script:
--   anon (logged out)    nothing
--   authenticated        own profile, workflows, nodes: read and write
--                        own app connections: read, WITHOUT token columns
--                        own runs: read
--   service_role         everything (the FastAPI backend and run worker)
-- =====================================================================

begin;

-- ---------------------------------------------------------------------
-- 1. Drop the older duplicate policies
-- ---------------------------------------------------------------------
drop policy if exists "own profile"                          on public.profiles;
drop policy if exists "Users manage own profile"             on public.profiles;
drop policy if exists "own workflows"                        on public.workflows;
drop policy if exists "Users manage own workflows"           on public.workflows;
drop policy if exists "own nodes"                            on public.nodes;
drop policy if exists "Users manage nodes of own workflows"  on public.nodes;
drop policy if exists "Users manage own app connections"     on public.app_connections;
drop policy if exists "read own runs"                        on public.execution_logs;
drop policy if exists "Users view own execution logs"        on public.execution_logs;

-- ---------------------------------------------------------------------
-- 2. The one policy per table (same as 001; recreated so this file is
--    complete on its own)
-- ---------------------------------------------------------------------
alter table public.profiles        enable row level security;
alter table public.workflows       enable row level security;
alter table public.nodes           enable row level security;
alter table public.app_connections enable row level security;
alter table public.execution_logs  enable row level security;

drop policy if exists profiles_own on public.profiles;
create policy profiles_own on public.profiles
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists workflows_own on public.workflows;
create policy workflows_own on public.workflows
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists nodes_own on public.nodes;
create policy nodes_own on public.nodes
  for all to authenticated
  using (exists (select 1 from public.workflows w
                 where w.workflow_id = nodes.workflow_id
                   and w.user_id = (select auth.uid())))
  with check (exists (select 1 from public.workflows w
                      where w.workflow_id = nodes.workflow_id
                        and w.user_id = (select auth.uid())));

drop policy if exists app_connections_read_own on public.app_connections;
create policy app_connections_read_own on public.app_connections
  for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists execution_logs_read_own on public.execution_logs;
create policy execution_logs_read_own on public.execution_logs
  for select to authenticated
  using (user_id = (select auth.uid()));

-- ---------------------------------------------------------------------
-- 3. Data API grants
-- ---------------------------------------------------------------------
grant usage on schema public to anon, authenticated, service_role;

revoke all on public.profiles, public.workflows, public.nodes,
              public.app_connections, public.execution_logs
  from anon, authenticated;

grant select, insert, update, delete
  on public.profiles, public.workflows, public.nodes
  to authenticated;

-- Token columns are left out on purpose.
grant select (connection_id, user_id, provider, account_label, external_account_id,
              is_default, status, expires_at, scopes, created_at)
  on public.app_connections to authenticated;

grant select on public.execution_logs to authenticated;

grant select, insert, update, delete
  on public.profiles, public.workflows, public.nodes,
     public.app_connections, public.execution_logs
  to service_role;

-- Functions: users call save/load; the backend may call them too.
revoke all on function public.save_workflow(uuid, text, text, jsonb, jsonb, text) from public, anon;
revoke all on function public.load_workflow(uuid) from public, anon;
grant execute on function public.save_workflow(uuid, text, text, jsonb, jsonb, text)
  to authenticated, service_role;
grant execute on function public.load_workflow(uuid) to authenticated, service_role;

-- save_workflow runs with the user's rights and calls the two fingerprint
-- helpers, so users keep execute on those (they only compare JSON).
revoke all on function public.node_fingerprint(jsonb) from public, anon;
revoke all on function public.graph_fingerprint(jsonb, jsonb) from public, anon;
grant execute on function public.node_fingerprint(jsonb) to authenticated, service_role;
grant execute on function public.graph_fingerprint(jsonb, jsonb) to authenticated, service_role;
-- Trigger functions are never called over the API.
revoke all on function public.handle_new_user() from public, anon, authenticated;
revoke all on function public.touch_updated_at() from public, anon, authenticated;

commit;
