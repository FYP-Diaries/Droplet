"""Error categories agreed with the engine (Ifra, app/services/engine/actions.py).
Kept here so a test fails if the two lists drift apart before the branches merge."""

ERROR_CATEGORIES_EXPECTED = frozenset(
    {"auth", "permission", "not_found", "invalid_input", "rate_limit", "network", "app_server", "ai", "timeout", "unknown"}
)