"""Retrieval: finds the help that answers a question (D-29).

The help pages in app/kb/ are cut into one chunk per section, embedded with
qwen3-embedding:0.6b (Ollama, 1024 numbers) and stored in knowledge_chunks.
search() embeds a question and returns the closest chunks through the
match_knowledge function: shared help, plus the asking user's own rows.

    build_help_index()   re-index the help pages
    search(question, user_id, count=5, sources=None)

To re-index after changing a help page, from the backend folder, with Ollama
running and the model pulled (ollama pull qwen3-embedding:0.6b):

    python -m app.services.retrieval

Re-indexing is cheap: a chunk whose text hasn't changed keeps its row (same
content_hash), and chunks of a page that no longer exist are removed.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings

KB_DIR = Path(__file__).resolve().parents[1] / "kb"
MAX_CHUNK = 4000  # knowledge_chunks.content is at most 4000 characters


class RetrievalError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


@dataclass
class Chunk:
    topic: str  # e.g. "using-droplet/limits" or "apps/slack"
    title: str  # e.g. "Limits: Common problems"
    content: str

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.content.encode()).hexdigest()


def _db():
    from app.core.database import supabase

    return supabase


# ----------------------------------------------------------------- Chunks


def chunks_of(page: Path) -> list[Chunk]:
    """One chunk per "## " section. Each starts with the page and section name,
    so a chunk still makes sense when it is read on its own."""
    text = page.read_text(encoding="utf-8")
    topic = f"{page.parent.name}/{page.stem}"
    title_match = re.match(r"#\s+(.+)", text)
    page_title = title_match.group(1).strip() if title_match else page.stem
    chunks = []
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        heading, _, body = section.partition("\n")
        body = body.strip()
        if not body:
            continue
        title = f"{page_title}: {heading.strip()}"
        chunks.append(Chunk(topic, title, f"{title}\n\n{body}"[:MAX_CHUNK]))
    return chunks


def help_chunks(kb_dir: Path = KB_DIR) -> list[Chunk]:
    return [c for page in sorted(kb_dir.glob("*/*.md")) for c in chunks_of(page)]


# ----------------------------------------------------------------- Embeddings


def embed(texts: list[str]) -> list[list[float]]:
    """Embeds texts with the local model through Ollama's OpenAI-style API."""
    if not texts:
        return []
    try:
        response = httpx.post(
            settings.OLLAMA_BASE_URL.rstrip("/") + "/embeddings",
            json={"model": settings.EMBED_MODEL, "input": texts},
            timeout=60,
        )
    except httpx.HTTPError as exc:
        raise RetrievalError(
            "Droplet couldn't reach the embedding model. Is Ollama running?"
        ) from exc
    if response.status_code != 200:
        raise RetrievalError(f"The embedding model said: {response.text[:200]}")
    vectors = [
        row["embedding"]
        for row in sorted(response.json()["data"], key=lambda r: r["index"])
    ]
    if any(len(v) != settings.EMBED_DIMENSIONS for v in vectors):
        raise RetrievalError(
            f"The embedding model must give {settings.EMBED_DIMENSIONS} numbers per text."
        )
    return vectors


def _as_vector(values: list[float]) -> str:
    # pgvector's text form, which PostgREST passes on unchanged.
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


# ----------------------------------------------------------------- Index


def build_help_index(
    kb_dir: Path = KB_DIR, embedder=embed, batch: int = 16
) -> dict[str, int]:
    """Brings the help rows of knowledge_chunks in line with the pages.
    Returns {"added": n, "kept": n, "removed": n}."""
    db = _db()
    wanted = help_chunks(kb_dir)
    existing = (
        db.table("knowledge_chunks")
        .select("chunk_id, topic, content_hash")
        .eq("source", "help")
        .execute()
    ).data or []
    have = {(row["topic"], row["content_hash"]): row["chunk_id"] for row in existing}
    new = [c for c in wanted if (c.topic, c.content_hash) not in have]

    for start in range(0, len(new), batch):
        part = new[start : start + batch]
        vectors = embedder([c.content for c in part])
        db.table("knowledge_chunks").insert(
            [
                {
                    "source": "help",
                    "topic": c.topic,
                    "title": c.title,
                    "content": c.content,
                    "content_hash": c.content_hash,
                    "embedding": _as_vector(v),
                    "embed_model": settings.EMBED_MODEL,
                    "metadata": {"page": c.topic + ".md"},
                }
                for c, v in zip(part, vectors, strict=True)
            ]
        ).execute()

    keep = {(c.topic, c.content_hash) for c in wanted}
    stale = [chunk_id for key, chunk_id in have.items() if key not in keep]
    for chunk_id in stale:
        db.table("knowledge_chunks").delete().eq("chunk_id", chunk_id).execute()
    return {"added": len(new), "kept": len(wanted) - len(new), "removed": len(stale)}


# ----------------------------------------------------------------- Search


def search(
    question: str,
    user_id: str | None,
    *,
    count: int = 5,
    sources: list[str] | None = None,
    embedder=embed,
) -> list[dict[str, Any]]:
    """The chunks closest to a question, best first, each with a similarity
    from 0 to 1. Shared help always counts; a user's own rows only for them."""
    question = (question or "").strip()
    if not question:
        return []
    [vector] = embedder([question])
    rows = (
        _db()
        .rpc(
            "match_knowledge",
            {
                "p_embedding": _as_vector(vector),
                "p_user_id": user_id,
                "p_count": max(1, min(count, 20)),
                "p_sources": sources,
            },
        )
        .execute()
    ).data or []
    return rows


if __name__ == "__main__":
    try:
        done = build_help_index()
    except RetrievalError as exc:
        raise SystemExit(exc.message) from exc
    print(f"Help index: {done['added']} added, {done['kept']} kept, {done['removed']} removed.")
