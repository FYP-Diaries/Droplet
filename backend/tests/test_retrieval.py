"""Retrieval: help pages cut into chunks, indexed once, and searched (D-29)."""

import uuid

import httpx
import pytest
from app.core.config import settings
from app.services import retrieval
from app.services.retrieval import (
    RetrievalError,
    build_help_index,
    chunks_of,
    help_chunks,
    search,
)


class Rows:
    """Just enough of the Supabase client for knowledge_chunks and match_knowledge."""

    def __init__(self):
        self.rows, self.rpc_calls = [], []

    def table(self, name):
        assert name == "knowledge_chunks"
        return Query(self)

    def rpc(self, name, params):
        self.rpc_calls.append((name, params))
        return Query(self, rpc=[{"topic": "using-droplet/limits", "similarity": 0.9}])


class Query:
    def __init__(self, db, rpc=None):
        self.db, self.filters, self.op, self.payload, self.rpc_rows = (
            db,
            [],
            "select",
            None,
            rpc,
        )

    def select(self, *_):
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def insert(self, rows):
        self.op, self.payload = "insert", rows
        return self

    def delete(self):
        self.op = "delete"
        return self

    def execute(self):
        result = type("R", (), {})()
        if self.rpc_rows is not None:
            result.data = self.rpc_rows
            return result
        hits = [r for r in self.db.rows if all(r.get(k) == v for k, v in self.filters)]
        if self.op == "insert":
            for row in self.payload:
                self.db.rows.append({"chunk_id": str(uuid.uuid4()), **row})
        elif self.op == "delete":
            for row in hits:
                self.db.rows.remove(row)
        result.data = hits
        return result


def fake_embedder(calls):
    def embedder(texts):
        calls.append(list(texts))
        return [[0.1] * settings.EMBED_DIMENSIONS for _ in texts]

    return embedder


@pytest.fixture
def db(monkeypatch):
    fake = Rows()
    monkeypatch.setattr(retrieval, "_db", lambda: fake)
    return fake


def page(tmp_path, name, text):
    folder = tmp_path / "using-droplet"
    folder.mkdir(exist_ok=True)
    path = folder / f"{name}.md"
    path.write_text(text, encoding="utf-8")
    return path


LIMITS = "# Limits\n\n## What it is\n\nA few limits.\n\n## How to use it\n\n15 runs a day.\n\n## Common problems\n\nRuns stopped.\n"


def test_a_page_becomes_one_chunk_per_section(tmp_path):
    chunks = chunks_of(page(tmp_path, "limits", LIMITS))
    assert [c.title for c in chunks] == [
        "Limits: What it is",
        "Limits: How to use it",
        "Limits: Common problems",
    ]
    assert chunks[1].topic == "using-droplet/limits"
    assert chunks[1].content.startswith("Limits: How to use it\n\n15 runs a day.")


def test_every_real_help_page_has_chunks_that_fit_the_table():
    chunks = help_chunks()
    assert len(chunks) >= 3 * 8
    assert all(0 < len(c.content) <= 4000 for c in chunks)


def test_indexing_twice_only_embeds_new_text(tmp_path, db):
    page(tmp_path, "limits", LIMITS)
    calls = []
    assert build_help_index(tmp_path, embedder=fake_embedder(calls)) == {
        "added": 3,
        "kept": 0,
        "removed": 0,
    }
    assert build_help_index(tmp_path, embedder=fake_embedder(calls)) == {
        "added": 0,
        "kept": 3,
        "removed": 0,
    }
    assert len(calls) == 1
    row = db.rows[0]
    assert row["source"] == "help" and row["embed_model"] == settings.EMBED_MODEL
    assert row["embedding"].startswith("[0.100000,")


def test_a_changed_section_replaces_its_old_chunk(tmp_path, db):
    path = page(tmp_path, "limits", LIMITS)
    build_help_index(tmp_path, embedder=fake_embedder([]))
    path.write_text(
        LIMITS.replace("15 runs a day.", "15 runs and AI answers a day."),
        encoding="utf-8",
    )
    assert build_help_index(tmp_path, embedder=fake_embedder([])) == {
        "added": 1,
        "kept": 2,
        "removed": 1,
    }
    assert len(db.rows) == 3


def test_search_asks_match_knowledge_for_this_user(db):
    rows = search(
        "How many runs do I get?",
        "u1",
        count=3,
        sources=["help"],
        embedder=fake_embedder([]),
    )
    [(name, params)] = db.rpc_calls
    assert name == "match_knowledge" and params["p_user_id"] == "u1"
    assert params["p_count"] == 3 and params["p_sources"] == ["help"]
    assert rows[0]["topic"] == "using-droplet/limits"


def test_an_empty_question_finds_nothing(db):
    assert search("  ", "u1", embedder=fake_embedder([])) == [] and db.rpc_calls == []


def test_ollama_not_running_is_a_plain_error(monkeypatch):
    def refused(*a, **k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(retrieval.httpx, "post", refused)
    with pytest.raises(RetrievalError, match="Ollama"):
        retrieval.embed(["hi"])


def test_a_model_with_the_wrong_size_is_refused(monkeypatch):
    response = httpx.Response(
        200, json={"data": [{"index": 0, "embedding": [0.1] * 10}]}
    )
    monkeypatch.setattr(retrieval.httpx, "post", lambda *a, **k: response)
    with pytest.raises(RetrievalError, match="1024"):
        retrieval.embed(["hi"])
