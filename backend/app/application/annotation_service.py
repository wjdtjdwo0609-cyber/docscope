import time
import uuid

from fastapi import HTTPException

from ..contexts.knowledge_annotation.domain import markup
from ..contexts.knowledge_annotation.domain.wikilinks import rewrite_wikilinks
from ..storage import sidecar
from .workspace_service import require_workspace


def move_node(rel_path: str, node_id: str, x: float, y: float, kind: str = "tree") -> dict:
    workspace = require_workspace()
    try:
        sidecar.patch_diagram_node(workspace, rel_path, kind, node_id, {"x": x, "y": y})
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="document not converted")
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"ok": True}


def rename_node(rel_path: str, node_id: str, new_label_value: str, kind: str = "tree") -> dict:
    workspace = require_workspace()
    new_label = new_label_value.strip()
    if not new_label:
        raise HTTPException(status_code=400, detail="empty label")

    data = sidecar.load(workspace, rel_path)
    if data is None:
        raise HTTPException(status_code=404, detail="document not converted")

    diagrams = data.get("diagrams") or {}
    active = diagrams.get(kind)
    if active is None:
        raise HTTPException(status_code=404, detail=f"diagram kind missing: {kind}")
    old_label = None
    for n in active.get("nodes", []):
        if n.get("id") == node_id:
            old_label = (n.get("label") or "").strip()
            break
    if old_label is None:
        raise HTTPException(status_code=404, detail="node not found")
    if old_label == new_label:
        return {"ok": True, "updated_refs": 0, "old_label": old_label, "new_label": new_label}

    for diagram_kind in ("tree", "mindmap"):
        diagram = diagrams.get(diagram_kind)
        if not diagram:
            continue
        for n in diagram.get("nodes", []):
            if n.get("id") == node_id:
                n["label"] = new_label
    sidecar.save(workspace, rel_path, data, rewrite_md=True)

    converted = sorted(sidecar.list_converted(workspace))
    old_canon = old_label.lower()
    updated = 0
    for rel in converted:
        document = sidecar.load(workspace, rel)
        if not document:
            continue
        changed = False
        memos = document.get("node_memos") or {}
        for _memo_node_id, memo in memos.items():
            content = memo.get("content") or ""
            new_content, count = rewrite_wikilinks(content, old_canon, new_label)
            if count > 0:
                memo["content"] = new_content
                memo["wikilinks"] = markup.extract_wikilinks(new_content)
                memo["updated_at"] = int(time.time())
                updated += count
                changed = True
        if changed:
            sidecar.save(workspace, rel, document, rewrite_md=True)

    return {
        "ok": True,
        "updated_refs": updated,
        "old_label": old_label,
        "new_label": new_label,
    }


def upsert_node_memo(rel_path: str, node_id: str, content: str) -> dict:
    workspace = require_workspace()
    try:
        return sidecar.upsert_node_memo(workspace, rel_path, node_id, content)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="document not converted")


def add_highlight(
    rel_path: str,
    text: str,
    prefix: str = "",
    suffix: str = "",
    color: str = "yellow",
) -> dict:
    workspace = require_workspace()
    highlight_id = f"hl-{uuid.uuid4().hex[:12]}"
    try:
        data = sidecar.add_highlight(
            workspace,
            rel_path,
            highlight_id,
            text=text,
            prefix=prefix,
            suffix=suffix,
            color=color,
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="document not converted")
    return {"highlight_id": highlight_id, "document": data}


def delete_highlight(rel_path: str, highlight_id: str) -> dict:
    workspace = require_workspace()
    try:
        return sidecar.delete_highlight(workspace, rel_path, highlight_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="document not converted")
