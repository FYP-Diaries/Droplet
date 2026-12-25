"""Plain-language error catalogue (Baseline 2.6).

Every failed step gets one category. The run screens show the category's
title and "what to do", plus the step's own message (e.g. "The Droplet app
is not in that channel."). The System Onboarding SLM will later read this
same catalogue to explain failures in more detail.

`retry` marks the categories Baseline 2.6 allows retries for.
"""

CATALOGUE: dict[str, dict] = {
    "auth": {
        "title": "Droplet couldn't sign in to the app",
        "what_to_do": "Reconnect the app, then run the workflow again.",
        "retry": False,
    },
    "permission": {
        "title": "The app didn't allow this",
        "what_to_do": "Check that Droplet has access to what this step uses, then run again.",
        "retry": False,
    },
    "not_found": {
        "title": "Something this step uses is missing",
        "what_to_do": "Open the step and pick it again. It may have been renamed or deleted.",
        "retry": False,
    },
    "invalid_input": {
        "title": "A setting in this step isn't right",
        "what_to_do": "Open the step and fix the highlighted fields.",
        "retry": False,
    },
    "rate_limit": {
        "title": "The app asked Droplet to slow down",
        "what_to_do": "Wait a minute and run again.",
        "retry": True,
    },
    "network": {
        "title": "Droplet couldn't reach the app",
        "what_to_do": "This is usually brief. Run again in a moment.",
        "retry": True,
    },
    "app_server": {
        "title": "The app had a problem on its side",
        "what_to_do": "This is usually brief. Run again in a moment.",
        "retry": True,
    },
    "ai": {
        "title": "The AI step couldn't finish",
        "what_to_do": "Try again. If it keeps failing, make the instructions shorter or clearer.",
        "retry": True,
    },
    "timeout": {
        "title": "This took too long",
        "what_to_do": "Runs stop after 3 minutes. Run again, or split the work into smaller workflows.",
        "retry": False,
    },
    "unknown": {
        "title": "Something unexpected went wrong",
        "what_to_do": "Run again. If it happens again, note the run ID and tell the team.",
        "retry": True,
    },
}

CATEGORIES = frozenset(CATALOGUE)


def explain(category: str | None) -> dict:
    """Title and next step for a category; unknown categories fall back safely."""
    key = category if category in CATALOGUE else "unknown"
    return {"category": key, **CATALOGUE[key]}


# Error categories agreed with the engine (app/services/engine/actions.py).
# A test fails if this list and CATALOGUE drift apart.
ERROR_CATEGORIES_EXPECTED = frozenset(
    {"auth", "permission", "not_found", "invalid_input", "rate_limit", "network", "app_server", "ai", "timeout", "unknown"}
)
