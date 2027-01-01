"""The security pass, as tests: every table has Row Level Security, the browser can
never read a secret column, and backend-only tables and functions stay backend-only.

These read the SQL files in supabase/migrations, so a new migration that forgets
one of these rules fails here before it reaches Supabase. docs/security.md has the
same checks as a query to run against the live database.
"""

import re
from pathlib import Path

MIGRATIONS = sorted((Path(__file__).resolve().parents[1] / "supabase" / "migrations").glob("*.sql"))
SQL = "\n".join(p.read_text(encoding="utf-8") for p in MIGRATIONS).lower()

# Columns that hold a secret, even encrypted: the browser must never be granted them.
SECRET_COLUMNS = {"encrypted_access_token", "encrypted_refresh_token", "encrypted_secrets", "event_secret_hash"}
# Tables the browser may write to itself (the rest are written only by the backend).
BROWSER_WRITES = {"profiles", "workflows", "nodes"}


def tables() -> set[str]:
    return set(re.findall(r"create table if not exists public\.(\w+)", SQL))


def test_the_migrations_are_numbered_in_order():
    numbers = [int(p.name[:3]) for p in MIGRATIONS]
    assert numbers == list(range(1, len(numbers) + 1))


def test_every_table_has_row_level_security():
    missing = [t for t in tables() if not re.search(rf"alter table public\.{t}\s+enable row level security", SQL)]
    assert missing == []


def test_every_table_has_a_policy_limiting_it_to_its_owner_or_shared_rows():
    for t in tables():
        policy = re.search(rf"create policy \w+ on public\.{t}\b(.*?);", SQL, re.S)
        assert policy, f"{t} has no policy"
        assert "auth.uid()" in policy.group(1), f"{t}'s policy doesn't check who is asking"


def test_no_secret_column_is_granted_to_the_browser():
    for grant in re.findall(r"grant select\s*\(([^)]*)\)\s*on public\.(\w+)\s+to ([^;]+);", SQL):
        columns, table, roles = grant
        if "authenticated" in roles or "anon" in roles:
            leaked = SECRET_COLUMNS & {c.strip() for c in columns.split(",")}
            assert not leaked, f"{table} grants {leaked} to the browser"


def test_tables_with_secrets_are_never_granted_whole_to_the_browser():
    for table in ("app_connections", "custom_apps", "app_triggers", "knowledge_chunks"):
        whole = re.findall(rf"grant [a-z,\s]+ on (?:[a-z_.,\s]*\b)?public\.{table}\b[^;]* to ([^;]+);", SQL)
        for roles in whole:
            assert "authenticated" not in roles and "anon" not in roles, f"all of {table} is granted to {roles}"


def test_the_browser_only_writes_its_own_workflow_tables():
    for tables_named, roles in re.findall(r"grant (?:[a-z,\s]*)(?:insert|update|delete)[a-z,\s]* on ([^;]+?) to ([^;]+);", SQL):
        if "authenticated" in roles or "anon" in roles:
            named = set(re.findall(r"public\.(\w+)", tables_named))
            assert named <= BROWSER_WRITES, f"the browser can write to {named - BROWSER_WRITES}"


def test_nothing_is_granted_to_anonymous_visitors():
    assert not re.search(r"grant (?!usage)[^;]* to [^;]*\banon\b", SQL)


def test_security_definer_functions_fix_their_search_path():
    for body in re.findall(r"security definer(.{0,200})", SQL, re.S):
        assert "set search_path" in body


def test_backend_only_functions_are_not_callable_from_the_browser():
    assert "grant execute on function public.match_knowledge(extensions.vector, uuid, integer, text[]) to service_role" in SQL
    assert not re.search(r"grant execute on function public\.match_knowledge[^;]*authenticated", SQL)