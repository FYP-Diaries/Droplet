"""Workflow routes require a login and pass the user's token to Supabase."""

import time

import jwt
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.database import user_db
from app.main import app

USER_ID = "11111111-1111-1111-1111-111111111111"
AUTH = {}


def token():
    now = int(time.time())
    return jwt.encode(
        {"sub": USER_ID, "aud": "authenticated",
         "iss": f"{settings.supabase_base_url}/auth/v1", "iat": now, "exp": now + 3600},
        settings.SUPABASE_JWT_SECRET,
        algorithm="HS256",
    )


class FakeQuery:
    def __init__(self, log, data):
        self.log, self.data = log, data

    def __getattr__(self, name):
        def step(*args, **kwargs):
            self.log.append((name, args))
            return self

        return step

    def execute(self):
        return type("R", (), {"data": self.data})()


class FakeDB:
    def __init__(self, data):
        self.log, self.data = [], data

    def table(self, name):
        self.log.append(("table", (name,)))
        return FakeQuery(self.log, self.data)

    def rpc(self, fn, params):
        self.log.append(("rpc", (fn, params)))
        return FakeQuery(self.log, self.data)


def send(method, url, db, **kwargs):
    app.dependency_overrides[user_db] = lambda: db
    try:
        return TestClient(app).request(
            method, url, headers={"Authorization": f"Bearer {token()}"}, **kwargs
        )
    finally:
        app.dependency_overrides.clear()


def test_list_requires_login():
    assert TestClient(app).get("/api/workflows").status_code == 401


def test_list_filters_by_logged_in_user():
    db = FakeDB([])
    assert send("GET", "/api/workflows", db).status_code == 200
    assert ("eq", ("user_id", USER_ID)) in db.log


def test_list_adds_the_apps_each_workflow_uses():
    rows = [
        {"workflow_id": "w1", "title": "A", "provider": "slack"},
        {"workflow_id": "w1", "title": "A", "provider": None},
    ]
    res = send("GET", "/api/workflows", FakeDB(rows))
    assert res.status_code == 200
    assert all(w["apps"] == ["slack"] for w in res.json())


def test_create_goes_through_atomic_save():
    db = FakeDB({"workflow_id": "w1", "nodes": []})
    body = {
        "title": "Slack ping",
        "nodes": [{"node_id": "t1", "node_type": "trigger", "action_name": "manual"}],
        "edges": [],
    }
    assert send("POST", "/api/workflows", db, json=body).status_code == 201
    fn, params = next(a for k, a in db.log if k == "rpc")
    assert fn == "save_workflow" and params["p_workflow_id"] is None
    assert params["p_nodes"][0]["node_id"] == "t1"


def test_nodes_without_edges_rejected():
    r = send("PUT", "/api/workflows/w1", FakeDB({}), json={"nodes": []})
    assert r.status_code == 422