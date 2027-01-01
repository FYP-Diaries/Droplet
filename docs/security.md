# Security: what protects users' data, and how to check it

This is the security pass from 30 Dec. Each rule below is checked automatically:

- `backend/tests/test_database_security.py` checks the SQL files.
- The other backend tests check the code.
- The query at the end checks the live Supabase database. Run it after any new migration.

## Who can see what

| Data | Where | Who can read it | Who can change it |
|---|---|---|---|
| Profile, workflows, steps | `profiles`, `workflows`, `nodes` | Only the owner (Row Level Security) | The owner |
| Runs | `execution_logs` | Only the owner | Only the backend |
| App sign-ins (Slack, Google, ...) | `app_connections` | The owner sees which apps are connected, **never the tokens** | Only the backend |
| Custom apps (the portal) | `custom_apps` | The owner sees the name, address, actions, events and event address. **Never the secrets** | Only the backend |
| Schedules, app starts | `schedules`, `app_triggers` | The owner (to show the next run) | Only the backend |
| Help for the assistant | `knowledge_chunks` | Shared help for everyone, plus only the user's own rows | Only the backend |

The browser talks to Supabase with the user's own login, so Row Level Security applies to every read.
The backend uses the service key only for work that isn't one user's request: the run worker, the scheduler, and app events.

## Secrets

- **App tokens and custom app secrets** (API key, password, OAuth client secret and tokens) are encrypted with `FERNET_SECRET_KEY` (`backend/app/core/crypto.py`) before they are stored. With no key set, Droplet refuses to store them. It never falls back to plain text.
- **The portal's event secret** is shown once and only its SHA-256 hash is stored. It is compared in constant time.
- **Slack events** are checked against the signing secret. Requests more than 5 minutes old are refused.
- **Logins** are Supabase tokens, checked for signature, expiry and audience on every request (`backend/app/core/security.py`).
- **Keys stay in `backend\.env` and `frontend\.env`**, which Git ignores. The frontend only ever has the public anon key.

## What the security pass changed

| Finding | Fix |
|---|---|
| An event (from the portal or Slack) was read in full before its size was checked | A body that says it's over the limit is refused before it is read (`api/events.py`). Portal events: 50 KB, Slack: 500 KB |
| Nothing stopped a future migration from leaving a table without Row Level Security, or granting a secret column to the browser | `test_database_security.py` fails if a table has no RLS or no owner check, if a secret column or a secrets table is granted to the browser, if the browser can write to a backend-only table, or if anything is granted to anonymous visitors |

These were checked and needed no change:

- every table has RLS;
- the browser can't read token or secret columns;
- `match_knowledge` is backend-only;
- security-definer functions fix their `search_path`;
- custom apps can't call private network addresses unless `ALLOW_LOCAL_CUSTOM_APPS` is on.

## Before going live (with [deploy.md](deploy.md))

- [ ] `ALLOW_LOCAL_CUSTOM_APPS` is **not** set on the server (it is only for a demo on one laptop).
- [ ] `FERNET_SECRET_KEY` on the server is a new key, kept somewhere safe. Losing it means every user connects their apps again.
- [ ] `backend\.env` was never committed: `git log --all -- backend/.env` prints nothing.
- [ ] The backend is served over HTTPS, and `FRONTEND_URL` is the real site address (CORS).
- [ ] In Supabase, **Authentication**, then **URL Configuration**, lists only the real site address and localhost.
- [ ] The query below shows no problems.

## Check the live database

In Supabase, open **SQL Editor**, paste this and press **Run**.

```sql
-- 1. Tables without Row Level Security
select 'RLS off: ' || tablename as problem
from pg_tables
where schemaname = 'public' and not rowsecurity
union all
-- 2. Secret columns the browser could read
select 'browser can read ' || table_name || '.' || column_name
from information_schema.column_privileges
where table_schema = 'public'
  and grantee in ('anon', 'authenticated')
  and privilege_type = 'SELECT'
  and column_name in ('encrypted_access_token', 'encrypted_refresh_token', 'encrypted_secrets', 'event_secret_hash')
union all
-- 3. Backend-only tables the browser could change
select 'browser can ' || lower(privilege_type) || ' ' || table_name
from information_schema.table_privileges
where table_schema = 'public'
  and grantee in ('anon', 'authenticated')
  and privilege_type in ('INSERT', 'UPDATE', 'DELETE')
  and table_name not in ('profiles', 'workflows', 'nodes')
union all
-- 4. Anything anonymous visitors can read
select 'anon can read ' || table_name
from information_schema.table_privileges
where table_schema = 'public' and grantee = 'anon'
union all
select 'ok' where true
order by 1;
```

If the only row is `ok`, everything passed. If any other row appears, the migration named in it was skipped or changed: run the migrations again in order (001 to the latest).