"""GitHub: the code behind the manifest (REST API)."""

import re
from typing import Any
from urllib.parse import quote

from app.services.connectors.base import Connection, ConnectorError, call, text

GITHUB_API = "https://api.github.com"
APP = "GitHub"
HEADERS = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "Droplet"}
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
ISSUE_LINK = re.compile(r"/(?:issues|pull)/(\d+)")
MAX_NEW = 20
MAX_BODY = 20_000


def _github(method: str, path: str, conn: Connection, **kwargs: Any) -> Any:
    try:
        return call(method, f"{GITHUB_API}{path}", APP, token=conn.access_token, headers=HEADERS, **kwargs)
    except ConnectorError as exc:
        if exc.category == "not_found":
            # GitHub answers 404, not 403, for a private repository you can't see.
            raise ConnectorError("not_found", "That repository or issue doesn't exist, or your GitHub account can't see it.") from exc
        raise


def _repo(config: dict[str, Any]) -> str:
    repo = text(config.get("repo")).strip()
    if not REPO.match(repo):
        raise ConnectorError("invalid_input", "Pick a repository.")
    owner, name = repo.split("/")
    return f"{quote(owner, safe='')}/{quote(name, safe='')}"


def issue_number(value: Any) -> int:
    raw = text(value).strip()
    match = ISSUE_LINK.search(raw)
    digits = match.group(1) if match else raw.lstrip("#")
    if not digits.isdigit():
        raise ConnectorError("invalid_input", "The issue number must be a number, like 42.")
    return int(digits)


def create_issue(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    repo = _repo(config)
    title = " ".join(text(config.get("title")).split())
    if not title:
        raise ConnectorError("invalid_input", "The issue title is empty.")
    body: dict[str, Any] = {"title": title}
    if text(config.get("body")).strip():
        body["body"] = text(config.get("body"))
    labels = [x.strip() for x in text(config.get("labels")).split(",") if x.strip()]
    if labels:
        body["labels"] = labels
    issue = _github("POST", f"/repos/{repo}/issues", conn, json=body)
    return {"url": text(issue.get("html_url")), "issue_number": issue.get("number"), "title": text(issue.get("title"))}


def comment_on_issue(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    repo = _repo(config)
    number = issue_number(config.get("issue_number"))
    comment = text(config.get("comment"))
    if not comment.strip():
        raise ConnectorError("invalid_input", "The comment is empty.")
    made = _github("POST", f"/repos/{repo}/issues/{number}/comments", conn, json={"body": comment})
    return {"url": text(made.get("html_url")), "comment_id": text(made.get("id"))}


def check_new_issue(config: dict[str, Any], conn: Connection, since: dict[str, Any]) -> dict[str, Any]:
    """Issues opened since the last check, oldest first. Pull requests don't count.

    `since` keeps the highest issue number seen. The first check only notes it.
    """
    repo = _repo(config)
    listed = _github("GET", f"/repos/{repo}/issues", conn, params={"state": "all", "sort": "created", "direction": "desc", "per_page": "50"})
    issues = [i for i in listed if "pull_request" not in i]
    top = max([i["number"] for i in listed] + [int(since.get("last") or 0)])  # PR numbers share the sequence
    if not since:
        return {"items": [], "since": {"last": top}}
    last = int(since.get("last") or 0)
    fresh = sorted((i for i in issues if i["number"] > last), key=lambda i: i["number"])[:MAX_NEW]
    items = [
        {
            "title": i.get("title") or "",
            "body": (i.get("body") or "")[:MAX_BODY],
            "author": (i.get("user") or {}).get("login") or "",
            "url": i.get("html_url") or "",
            "issue_number": i["number"],
        }
        for i in fresh
    ]
    newest = fresh[-1]["number"] if len(fresh) == MAX_NEW else top  # leave the rest for the next check
    return {"items": items, "since": {"last": newest}}


def list_repos(conn: Connection) -> list[dict[str, str]]:
    repos: list[dict[str, Any]] = []
    for page in range(1, 4):  # at most 300
        batch = _github(
            "GET",
            "/user/repos",
            conn,
            params={"per_page": "100", "page": str(page), "sort": "updated", "affiliation": "owner,collaborator,organization_member"},
        )
        repos += batch
        if len(batch) < 100:
            break
    return [{"value": r["full_name"], "label": r["full_name"] + (" (private)" if r.get("private") else "")} for r in repos if not r.get("archived")]