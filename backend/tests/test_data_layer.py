"""Token encryption, plain error messages, the timezone route and the run record shape."""

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

from app.core import crypto
from app.main import app
from app.models.log import RunOutcome
from app.services.engine.runner import execute
from tests.test_workflows_api import USER_ID, FakeDB, send


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setattr(crypto.settings, "FERNET_SECRET_KEY", Fernet.generate_key().decode())
    crypto._fernet.cache_clear()
    yield
    crypto._fernet.cache_clear()


def test_tokens_are_stored_encrypted_and_read_back(key):
    stored = crypto.encrypt_token("xoxb-secret")
    assert "xoxb-secret" not in stored
    assert crypto.decrypt_token(stored) == "xoxb-secret"
    assert crypto.encrypt_token(None) is None


def test_no_key_means_no_plain_text_fallback(monkeypatch):
    monkeypatch.setattr(crypto.settings, "FERNET_SECRET_KEY", "")
    crypto._fernet.cache_clear()
    with pytest.raises(crypto.TokenCryptoError):
        crypto.encrypt_token("xoxb-secret")
    crypto._fernet.cache_clear()


def test_tampered_token_is_refused(key):
    with pytest.raises(crypto.TokenCryptoError):
        crypto.decrypt_token("not-a-real-token")


def test_bad_request_comes_back_as_one_sentence():
    r = send("PUT", "/api/auth/timezone", FakeDB([]), json={})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_database_error_comes_back_as_one_sentence():
    class BrokenDB(FakeDB):
        def table(self, name):
            raise APIError({"message": "boom", "code": "XX000"})

    r = send("GET", "/api/auth/me", BrokenDB([]))
    assert r.status_code == 503
    assert isinstance(r.json()["detail"], str)


def test_timezone_is_saved_for_the_logged_in_user():
    db = FakeDB([])
    r = send("PUT", "/api/auth/timezone", db, json={"timezone": "Asia/Karachi"})
    assert r.status_code == 200
    assert ("update", ({"timezone": "Asia/Karachi"},)) in db.log
    assert ("eq", ("user_id", USER_ID)) in db.log


def test_unknown_timezone_is_refused():
    r = send("PUT", "/api/auth/timezone", FakeDB([]), json={"timezone": "Mars/Base"})
    assert r.status_code == 422
    assert "timezone" in r.json()["detail"].lower()


def test_timezone_needs_login():
    assert TestClient(app).put("/api/auth/timezone", json={"timezone": "UTC"}).status_code == 401


def test_engine_output_matches_the_run_record():
    snapshot = {
        "nodes": [{"node_id": "t", "node_type": "trigger", "action_name": "manual", "config": {}}],
        "edges": [],
    }
    outcome = RunOutcome.model_validate(execute(snapshot, action_runner=lambda *a: {}))
    assert outcome.status == "success"
    assert outcome.node_results[0].status == "success"