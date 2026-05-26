import re
import time
from pathlib import Path
from typing import Optional

from fastapi import HTTPException

from ..analyze import semantic_index
from ..contexts.knowledge_annotation.domain import markup
from ..contexts.workspace_catalog.application import workspace_catalog_service
from ..db import get_conn, get_setting, set_setting
from ..ingest.url import import_url
from ..storage import sidecar


def require_workspace() -> Path:
    path = get_setting("current_workspace")
    if not path:
        raise HTTPException(status_code=400, detail="no workspace open")
    p = Path(path).expanduser()
    if not p.exists() or not p.is_dir():
        raise HTTPException(status_code=404, detail=f"workspace path missing: {p}")
    return p


def open_workspace(path_value: str) -> dict:
    path = Path(path_value).expanduser().resolve()
    if not path.exists() or not path.is_dir():
        raise HTTPException(status_code=404, detail=f"folder not found: {path}")
    now = int(time.time())
    set_setting("current_workspace", str(path))
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO workspaces(path, added_at, last_opened_at) VALUES(?, ?, ?) "
            "ON CONFLICT(path) DO UPDATE SET last_opened_at = excluded.last_opened_at",
            (str(path), now, now),
        )
    return describe_workspace(path)


def current_workspace() -> dict:
    path = get_setting("current_workspace")
    if not path:
        return {"path": None, "files": [], "recent": recent_workspaces()}
    p = Path(path)
    if not p.exists():
        return {"path": path, "files": [], "error": "not_found", "recent": recent_workspaces()}
    return describe_workspace(p)


def refresh_workspace() -> dict:
    return describe_workspace(require_workspace())


def close_workspace() -> dict:
    set_setting("current_workspace", "")
    return {"ok": True, "recent": recent_workspaces()}


def create_moc(
    name_value: str,
    tag: Optional[str] = None,
    title_value: Optional[str] = None,
    extra_links: Optional[list[str]] = None,
) -> dict:
    workspace = require_workspace()
    name = (name_value or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="empty name")
    safe = re.sub(r"[\\/:*?\"<>|]+", "", name).strip()
    if not safe:
        raise HTTPException(status_code=400, detail="invalid name")
    rel = f"{safe}.moc.md"
    dest = workspace / rel
    if dest.exists():
        raise HTTPException(status_code=409, detail=f"already exists: {rel}")

    title = title_value or safe
    lines = [f"# {title}", ""]
    if tag:
        lines.append(f"_tag:_ `#{tag}`")
        lines.append("")
    lines.append("## 관련 노드")
    lines.append("")

    if tag:
        canon = tag.lower()
        for rel_p in sorted(sidecar.list_converted(workspace)):
            data = sidecar.load(workspace, rel_p)
            if not data:
                continue
            memos = data.get("node_memos") or {}
            diagrams = data.get("diagrams") or {}
            tree_nodes = {n["id"]: n for n in ((diagrams.get("tree") or {}).get("nodes") or [])}
            for node_id, memo in memos.items():
                tags_ = memo.get("tags")
                if tags_ is None:
                    tags_ = markup.extract_tags(memo.get("content") or "")
                if any((t or "").lower() == canon for t in tags_):
                    node = tree_nodes.get(node_id) or {}
                    label = node.get("label") or "(이름 없음)"
                    title_doc = data.get("title") or rel_p
                    lines.append(f"- [[{label}]] — {title_doc}")
    if extra_links:
        for lbl in extra_links:
            lbl = lbl.strip()
            if lbl:
                lines.append(f"- [[{lbl}]]")

    if len(lines) <= 4:
        lines.append("(여기에 링크를 추가해주세요)")
    lines.append("")

    dest.write_text("\n".join(lines), encoding="utf-8")
    return {
        "rel_path": rel,
        "name": safe,
        "workspace": describe_workspace(workspace),
    }


def import_url_to_workspace(url_value: str) -> dict:
    workspace = require_workspace()
    url = url_value.strip()
    if not url:
        raise HTTPException(status_code=400, detail="empty url")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        rel_path, title, saved_path = import_url(url, workspace)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"url import failed: {e}")
    return {
        "rel_path": rel_path,
        "title": title,
        "saved_path": saved_path,
        "workspace": describe_workspace(workspace),
    }


def describe_workspace(path: Path) -> dict:
    return {
        "path": str(path),
        "name": path.name,
        "files": workspace_catalog_service.scan_workspace(path),
        "recent": recent_workspaces(),
    }


def recent_workspaces() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT path, last_opened_at FROM workspaces ORDER BY last_opened_at DESC LIMIT 10"
        ).fetchall()
    return [dict(r) for r in rows]


def workspace_overview(folder: Optional[str] = None) -> dict:
    workspace = require_workspace()
    converted = sorted(sidecar.list_converted(workspace))
    if folder:
        prefix = folder.rstrip("/") + "/"
        converted = [r for r in converted if r.startswith(prefix)]
    documents: list[dict] = []

    col_count = max(1, int(len(converted) ** 0.5))
    region_w = 1200
    region_h = 800
    gap = 120

    all_nodes: list[dict] = []
    all_edges: list[dict] = []

    for idx, rel in enumerate(converted):
        data = sidecar.load(workspace, rel)
        if not data:
            continue
        tree_diag = (data.get("diagrams") or {}).get("tree") or {}
        row = idx // col_count
        col = idx % col_count
        offset_x = col * (region_w + gap)
        offset_y = row * (region_h + gap)

        prefix = f"{rel}::"
        for n in tree_diag.get("nodes", []):
            all_nodes.append(
                {
                    **n,
                    "id": prefix + n["id"],
                    "parent_id": (prefix + n["parent_id"]) if n.get("parent_id") else None,
                    "x": n["x"] + offset_x,
                    "y": n["y"] + offset_y,
                    "doc_rel_path": rel,
                    "doc_title": data.get("title", rel),
                }
            )
        for e in tree_diag.get("edges", []):
            all_edges.append(
                {
                    **e,
                    "id": prefix + e["id"],
                    "source_id": prefix + e["source_id"],
                    "target_id": prefix + e["target_id"],
                    "doc_rel_path": rel,
                }
            )
        documents.append(
            {
                "rel_path": rel,
                "title": data.get("title", rel),
                "origin_x": offset_x,
                "origin_y": offset_y,
                "width": region_w,
                "height": region_h,
            }
        )

    return {
        "workspace": str(workspace),
        "documents": documents,
        "nodes": all_nodes,
        "edges": all_edges,
    }


def workspace_tags() -> dict:
    workspace = require_workspace()
    converted = sorted(sidecar.list_converted(workspace))

    occurrences: dict[str, list[dict]] = {}
    for rel in converted:
        data = sidecar.load(workspace, rel)
        if not data:
            continue
        memos = data.get("node_memos") or {}
        diagrams = data.get("diagrams") or {}
        tree_nodes = {n["id"]: n for n in ((diagrams.get("tree") or {}).get("nodes") or [])}
        mindmap_nodes = {n["id"]: n for n in ((diagrams.get("mindmap") or {}).get("nodes") or [])}
        for node_id, memo in memos.items():
            tags = memo.get("tags")
            if tags is None:
                tags = markup.extract_tags(memo.get("content") or "")
            for t in tags:
                canon = t.lower()
                occurrences.setdefault(canon, []).append(
                    {
                        "rel_path": rel,
                        "node_id": node_id,
                        "node_label": (
                            (tree_nodes.get(node_id) or mindmap_nodes.get(node_id) or {}).get("label")
                            or ""
                        ),
                        "tag": t,
                    }
                )

    tags_out = [
        {
            "tag": canon,
            "display": occs[0]["tag"],
            "count": len(occs),
            "occurrences": occs,
        }
        for canon, occs in sorted(occurrences.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]
    return {"workspace": str(workspace), "tags": tags_out}


def workspace_backlinks(target: str) -> dict:
    workspace = require_workspace()
    target_canon = target.strip().lower()
    converted = sorted(sidecar.list_converted(workspace))

    results: list[dict] = []
    for rel in converted:
        data = sidecar.load(workspace, rel)
        if not data:
            continue
        memos = data.get("node_memos") or {}
        diagrams = data.get("diagrams") or {}
        tree_nodes = {n["id"]: n for n in ((diagrams.get("tree") or {}).get("nodes") or [])}
        mindmap_nodes = {n["id"]: n for n in ((diagrams.get("mindmap") or {}).get("nodes") or [])}
        for node_id, memo in memos.items():
            wls = memo.get("wikilinks")
            if wls is None:
                wls = markup.extract_wikilinks(memo.get("content") or "")
            hit = any((w or "").lower() == target_canon for w in wls)
            if not hit:
                continue
            node = tree_nodes.get(node_id) or mindmap_nodes.get(node_id) or {}
            results.append(
                {
                    "rel_path": rel,
                    "doc_title": data.get("title", rel),
                    "node_id": node_id,
                    "node_label": node.get("label", ""),
                    "memo_excerpt": (memo.get("content") or "")[:160],
                }
            )
    return {"target": target, "count": len(results), "references": results}


def workspace_node_labels() -> dict:
    workspace = require_workspace()
    converted = sorted(sidecar.list_converted(workspace))
    seen: dict[str, dict] = {}
    for rel in converted:
        data = sidecar.load(workspace, rel)
        if not data:
            continue
        diagrams = data.get("diagrams") or {}
        tree = (diagrams.get("tree") or {}).get("nodes") or []
        for n in tree:
            label = (n.get("label") or "").strip()
            if not label:
                continue
            canon = label.lower()
            entry = seen.setdefault(canon, {"label": label, "rel_paths": set()})
            entry["rel_paths"].add(rel)
    labels = [
        {"label": v["label"], "rel_paths": sorted(v["rel_paths"])}
        for v in seen.values()
    ]
    labels.sort(key=lambda d: d["label"].lower())
    return {"count": len(labels), "labels": labels}


async def suggest_links(
    rel_path: str,
    node_id: str,
    limit: Optional[int] = 6,
    min_score: Optional[float] = 0.55,
) -> dict:
    workspace = require_workspace()
    try:
        suggestions = await semantic_index.suggest_links(
            workspace,
            rel_path,
            node_id,
            limit=limit or 6,
            min_score=min_score if min_score is not None else 0.55,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"embedding call failed: {e}")
    return {"count": len(suggestions), "suggestions": suggestions}


async def semantic_search(
    query: str,
    limit: Optional[int] = 8,
    min_score: Optional[float] = 0.45,
) -> dict:
    workspace = require_workspace()
    try:
        results = await semantic_index.search(
            workspace,
            query,
            limit=limit or 8,
            min_score=min_score if min_score is not None else 0.45,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"embedding call failed: {e}")
    return {"count": len(results), "results": results}


async def workspace_reindex() -> dict:
    workspace = require_workspace()
    try:
        result = await semantic_index.refresh(workspace, force=True)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"embedding call failed: {e}")
    return {"ok": True, **result["stats"]}
