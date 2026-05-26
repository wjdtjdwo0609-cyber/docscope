"""Workspace-wide node embedding index for cross-document link suggestion.

Each entry = one node (from the tree diagram) with its label, optional summary,
and memo content. Vector is cached under `.docscope/_embeddings.json`. Incremental:
re-embed only nodes whose (label + memo content) hash has changed.
"""

import hashlib
import json
import time
from pathlib import Path
from typing import Optional

from ..llm import embeddings as emb
from ..storage import sidecar

INDEX_FILE = "_embeddings.json"
INDEX_VERSION = 1


def _index_path(workspace: Path) -> Path:
    return workspace / sidecar.SIDECAR_DIR / INDEX_FILE


def _text_for_node(label: str, summary: str, memo: str) -> str:
    parts = [label.strip()]
    if summary and summary.strip():
        parts.append(summary.strip())
    if memo and memo.strip():
        parts.append(memo.strip())
    return "\n".join(parts)


def _hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def load_index(workspace: Path) -> dict:
    p = _index_path(workspace)
    if not p.exists():
        return {"version": INDEX_VERSION, "model": emb.DEFAULT_EMBED_MODEL, "entries": {}}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if data.get("version") != INDEX_VERSION:
            return {"version": INDEX_VERSION, "model": emb.DEFAULT_EMBED_MODEL, "entries": {}}
        return data
    except Exception:
        return {"version": INDEX_VERSION, "model": emb.DEFAULT_EMBED_MODEL, "entries": {}}


def save_index(workspace: Path, index: dict) -> None:
    p = _index_path(workspace)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")


def _entry_key(rel_path: str, node_id: str) -> str:
    return f"{rel_path}::{node_id}"


def _collect_nodes(workspace: Path) -> list[dict]:
    """Walk the workspace and return every tree node with its text payload."""
    out: list[dict] = []
    for rel in sorted(sidecar.list_converted(workspace)):
        data = sidecar.load(workspace, rel)
        if not data:
            continue
        diagrams = data.get("diagrams") or {}
        tree = (diagrams.get("tree") or {}).get("nodes") or []
        memos = data.get("node_memos") or {}
        for n in tree:
            node_id = n.get("id")
            if not node_id:
                continue
            label = n.get("label") or ""
            summary = n.get("summary") or ""
            memo = (memos.get(node_id) or {}).get("content") or ""
            out.append(
                {
                    "rel_path": rel,
                    "doc_title": data.get("title", rel),
                    "node_id": node_id,
                    "label": label,
                    "summary": summary,
                    "memo": memo,
                    "text": _text_for_node(label, summary, memo),
                }
            )
    return out


async def refresh(workspace: Path, *, force: bool = False) -> dict:
    """Rebuild the index incrementally. Returns the index dict and stats."""
    index = load_index(workspace)
    entries: dict[str, dict] = index.get("entries") or {}
    nodes = _collect_nodes(workspace)
    seen_keys: set[str] = set()
    added = 0
    updated = 0
    reused = 0

    for node in nodes:
        key = _entry_key(node["rel_path"], node["node_id"])
        seen_keys.add(key)
        digest = _hash(node["text"])
        existing = entries.get(key)
        if not force and existing and existing.get("hash") == digest and existing.get("vector"):
            # refresh the live metadata (label/memo preview) but keep the vector
            existing["label"] = node["label"]
            existing["doc_title"] = node["doc_title"]
            existing["preview"] = (node["memo"] or node["summary"] or "")[:160]
            reused += 1
            continue
        if not node["text"].strip():
            entries.pop(key, None)
            continue
        vec = await emb.embed(node["text"])
        if not vec:
            # keep any prior vector rather than losing it
            continue
        entries[key] = {
            "rel_path": node["rel_path"],
            "doc_title": node["doc_title"],
            "node_id": node["node_id"],
            "label": node["label"],
            "preview": (node["memo"] or node["summary"] or "")[:160],
            "hash": digest,
            "vector": vec,
            "updated_at": int(time.time()),
        }
        if existing:
            updated += 1
        else:
            added += 1

    # prune entries for nodes that no longer exist
    dead = [k for k in entries.keys() if k not in seen_keys]
    for k in dead:
        entries.pop(k, None)

    index["entries"] = entries
    index["updated_at"] = int(time.time())
    index["model"] = emb.DEFAULT_EMBED_MODEL
    save_index(workspace, index)
    return {
        "index": index,
        "stats": {
            "total": len(entries),
            "added": added,
            "updated": updated,
            "reused": reused,
            "removed": len(dead),
        },
    }


async def search(
    workspace: Path,
    query: str,
    *,
    limit: int = 8,
    min_score: float = 0.45,
) -> list[dict]:
    """Free-text semantic search across all indexed nodes. Auto-refreshes."""
    q = (query or "").strip()
    if not q:
        return []
    await refresh(workspace)
    index = load_index(workspace)
    entries: dict[str, dict] = index.get("entries") or {}
    if not entries:
        return []
    q_vec = await emb.embed(q)
    if not q_vec:
        return []
    scored: list[tuple[float, dict]] = []
    for ent in entries.values():
        vec = ent.get("vector")
        if not vec:
            continue
        score = emb.cosine(q_vec, vec)
        if score < min_score:
            continue
        scored.append((score, ent))
    scored.sort(key=lambda t: t[0], reverse=True)
    out: list[dict] = []
    for score, ent in scored[:limit]:
        out.append(
            {
                "rel_path": ent["rel_path"],
                "doc_title": ent["doc_title"],
                "node_id": ent["node_id"],
                "label": ent["label"],
                "preview": ent.get("preview") or "",
                "score": round(float(score), 4),
            }
        )
    return out


async def suggest_links(
    workspace: Path,
    rel_path: str,
    node_id: str,
    *,
    limit: int = 6,
    min_score: float = 0.55,
    cross_doc_only: bool = True,
) -> list[dict]:
    """Return top-k candidate nodes similar to (rel_path, node_id).

    Auto-refreshes the index first so callers don't need a separate step.
    """
    await refresh(workspace)
    index = load_index(workspace)
    entries: dict[str, dict] = index.get("entries") or {}
    source_key = _entry_key(rel_path, node_id)
    src = entries.get(source_key)
    if not src or not src.get("vector"):
        return []
    src_vec = src["vector"]
    src_label_canon = (src.get("label") or "").strip().lower()

    scored: list[tuple[float, dict]] = []
    for key, ent in entries.items():
        if key == source_key:
            continue
        if cross_doc_only and ent.get("rel_path") == rel_path:
            continue
        # never suggest the node itself (same canonical label in another doc is fine)
        vec = ent.get("vector")
        if not vec:
            continue
        score = emb.cosine(src_vec, vec)
        if score < min_score:
            continue
        # slight demotion for identical-label matches (the user already knows about them)
        if (ent.get("label") or "").strip().lower() == src_label_canon:
            score *= 0.95
        scored.append((score, ent))

    scored.sort(key=lambda t: t[0], reverse=True)
    out: list[dict] = []
    for score, ent in scored[:limit]:
        out.append(
            {
                "rel_path": ent["rel_path"],
                "doc_title": ent["doc_title"],
                "node_id": ent["node_id"],
                "label": ent["label"],
                "preview": ent.get("preview") or "",
                "score": round(float(score), 4),
            }
        )
    return out
