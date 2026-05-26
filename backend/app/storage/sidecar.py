"""Workspace-rooted sidecar store.

Authoritative per-document state lives in JSON under `<workspace>/.docscope/<rel_path>.json`.
A human-readable Mermaid .md is mirrored next to the original as `<stem>.docscope.md`.

Schema v2 stores multiple diagram kinds (tree / mindmap / graph / flow) in a
`diagrams` map; v1 files are migrated on load.
"""

import json
import time
from pathlib import Path
from typing import Optional

from ..contexts.knowledge_annotation.domain import markup
from . import mermaid

SCHEMA_VERSION = 2
SIDECAR_DIR = ".docscope"
MD_SUFFIX = ".docscope.md"

VALID_KINDS = ("tree", "mindmap", "flow")


def _json_path(workspace: Path, rel_path: str) -> Path:
    return workspace / SIDECAR_DIR / f"{rel_path}.json"


def _md_path(workspace: Path, rel_path: str) -> Path:
    source = workspace / rel_path
    return source.with_name(source.stem + MD_SUFFIX)


def _ensure_parent(p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)


def _migrate_to_v2(data: dict) -> dict:
    """Move top-level nodes/edges (v1) into diagrams.tree (v2)."""
    if data.get("version") == 2:
        return data
    nodes = data.pop("nodes", None)
    edges = data.pop("edges", None)
    diagrams = data.setdefault("diagrams", {})
    if nodes is not None and "tree" not in diagrams:
        diagrams["tree"] = {
            "nodes": nodes,
            "edges": edges or [],
            "generated_at": data.get("ingested_at", int(time.time())),
            "model": (data.get("models") or {}).get("structure"),
        }
    data.setdefault("active_diagram", "tree")
    data["version"] = 2
    return data


def load(workspace: Path, rel_path: str) -> Optional[dict]:
    p = _json_path(workspace, rel_path)
    if not p.exists():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    return _migrate_to_v2(data)


def save(workspace: Path, rel_path: str, data: dict, *, rewrite_md: bool = True) -> None:
    data["updated_at"] = int(time.time())
    data["version"] = SCHEMA_VERSION
    data.setdefault("source", rel_path)
    data.setdefault("active_diagram", "tree")

    jp = _json_path(workspace, rel_path)
    _ensure_parent(jp)
    jp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    if rewrite_md:
        _write_md(workspace, rel_path, data)


def _write_md(workspace: Path, rel_path: str, data: dict) -> None:
    """Mermaid sidecar always reflects the *tree* diagram (the canonical structure).
    Mindmap/flow/graph are app-internal views and aren't serialized to .md."""
    mp = _md_path(workspace, rel_path)
    _ensure_parent(mp)
    tree = (data.get("diagrams") or {}).get("tree") or {}
    md = mermaid.render(
        title=data.get("title", rel_path),
        source=rel_path,
        nodes=tree.get("nodes", []),
        edges=tree.get("edges", []),
        node_memos=data.get("node_memos", {}),
        model=(data.get("models") or {}).get("structure"),
    )
    mp.write_text(md, encoding="utf-8")


def delete(workspace: Path, rel_path: str) -> None:
    for p in (_json_path(workspace, rel_path), _md_path(workspace, rel_path)):
        if p.exists():
            p.unlink()


def exists(workspace: Path, rel_path: str) -> bool:
    return _json_path(workspace, rel_path).exists()


def list_converted(workspace: Path) -> set[str]:
    root = workspace / SIDECAR_DIR
    if not root.exists():
        return set()
    out: set[str] = set()
    for p in root.rglob("*.json"):
        rel = p.relative_to(root)
        rel_str = str(rel)
        if rel_str.endswith(".json"):
            out.add(rel_str[:-5])
    return out


# ---------- diagrams ----------


def set_diagram(workspace: Path, rel_path: str, kind: str, diagram: dict) -> dict:
    if kind not in VALID_KINDS:
        raise ValueError(f"invalid kind: {kind}")
    data = load(workspace, rel_path)
    if data is None:
        raise FileNotFoundError(rel_path)
    data.setdefault("diagrams", {})[kind] = {
        **diagram,
        "generated_at": int(time.time()),
    }
    rewrite_md = kind == "tree"
    save(workspace, rel_path, data, rewrite_md=rewrite_md)
    return data


def set_active_diagram(workspace: Path, rel_path: str, kind: str) -> dict:
    if kind not in VALID_KINDS:
        raise ValueError(f"invalid kind: {kind}")
    data = load(workspace, rel_path)
    if data is None:
        raise FileNotFoundError(rel_path)
    data["active_diagram"] = kind
    save(workspace, rel_path, data, rewrite_md=False)
    return data


def patch_diagram_node(
    workspace: Path, rel_path: str, kind: str, node_id: str, updates: dict
) -> dict:
    data = load(workspace, rel_path)
    if data is None:
        raise FileNotFoundError(rel_path)
    diagram = (data.get("diagrams") or {}).get(kind)
    if diagram is None:
        raise KeyError(f"diagram {kind} missing")
    touched = False
    for n in diagram["nodes"]:
        if n["id"] == node_id:
            for k, v in updates.items():
                if k in ("x", "y", "label", "summary"):
                    n[k] = v
            touched = True
            break
    if not touched:
        raise KeyError(node_id)
    save(workspace, rel_path, data, rewrite_md=("label" in updates or "summary" in updates) and kind == "tree")
    return data


# ---------- memos + highlights (unchanged semantics, keyed against tree diagram) ----------


def upsert_node_memo(workspace: Path, rel_path: str, node_id: str, content: str) -> dict:
    data = load(workspace, rel_path)
    if data is None:
        raise FileNotFoundError(rel_path)
    memos = data.setdefault("node_memos", {})
    if content.strip() == "":
        memos.pop(node_id, None)
    else:
        memos[node_id] = {
            "content": content,
            "updated_at": int(time.time()),
            "tags": markup.extract_tags(content),
            "wikilinks": markup.extract_wikilinks(content),
        }
    save(workspace, rel_path, data)
    return data


def add_highlight(
    workspace: Path,
    rel_path: str,
    highlight_id: str,
    *,
    text: str,
    prefix: str,
    suffix: str,
    color: str,
) -> dict:
    data = load(workspace, rel_path)
    if data is None:
        raise FileNotFoundError(rel_path)
    highlights = data.setdefault("highlights", [])
    highlights.append(
        {
            "id": highlight_id,
            "text": text,
            "prefix": prefix,
            "suffix": suffix,
            "color": color,
            "created_at": int(time.time()),
        }
    )
    save(workspace, rel_path, data, rewrite_md=False)
    return data


def delete_highlight(workspace: Path, rel_path: str, highlight_id: str) -> dict:
    data = load(workspace, rel_path)
    if data is None:
        raise FileNotFoundError(rel_path)
    highlights = data.get("highlights") or []
    data["highlights"] = [h for h in highlights if h["id"] != highlight_id]
    save(workspace, rel_path, data, rewrite_md=False)
    return data
