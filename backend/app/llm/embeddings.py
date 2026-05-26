"""Ollama-backed text embeddings for cross-document link suggestions.

Uses `nomic-embed-text` (274MB, 768-dim) — fast enough to embed every node
memo on demand and cache the vectors. Kept minimal: local-only, no batching
API needed at workspace scale (<1k nodes typical).
"""

import os
from typing import Optional

import httpx

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
DEFAULT_EMBED_MODEL = "nomic-embed-text"
TIMEOUT = httpx.Timeout(30.0, connect=5.0)


async def embed(text: str, model: str = DEFAULT_EMBED_MODEL) -> Optional[list[float]]:
    """Return a single embedding vector, or None if the call fails."""
    if not text.strip():
        return None
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        r = await client.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": model, "prompt": text},
        )
        r.raise_for_status()
        data = r.json()
        vec = data.get("embedding")
        if not vec:
            return None
        return vec


async def embed_many(texts: list[str], model: str = DEFAULT_EMBED_MODEL) -> list[Optional[list[float]]]:
    """Embed a batch sequentially (Ollama's API is one-at-a-time for embeddings)."""
    out: list[Optional[list[float]]] = []
    for t in texts:
        out.append(await embed(t, model=model))
    return out


def cosine(a: list[float], b: list[float]) -> float:
    """Plain cosine similarity. Both vectors assumed non-empty, same length."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / ((na ** 0.5) * (nb ** 0.5))
