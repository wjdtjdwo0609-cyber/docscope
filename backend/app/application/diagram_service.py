import asyncio
import re
import sys
import time
from typing import Optional

from fastapi import HTTPException

from ..contexts.workspace_catalog.application import workspace_catalog_service
from ..diagram.flow import flow_to_nodes_edges, flow_via_llm
from ..diagram.mindmap import mindmap_from_tree
from ..llm import dispatcher as llm_dispatcher
from ..state import BULK_DIAGRAM_STATUS
from ..storage import sidecar
from .document_service import (
    DIAGRAM_CANDIDATE_TYPES,
    LLM_HARD_TIMEOUT_S,
    convert_document,
    load_text,
)
from .workspace_service import require_workspace


def bulk_generate_status() -> dict:
    return dict(BULK_DIAGRAM_STATUS)


async def generate_diagram(rel_path: str, kind: str, regenerate: bool = False) -> dict:
    workspace = require_workspace()
    if kind not in ("mindmap", "flow"):
        raise HTTPException(status_code=400, detail=f"unknown kind: {kind}")

    data = sidecar.load(workspace, rel_path)
    if data is None:
        raise HTTPException(status_code=404, detail="document not converted")

    existing = (data.get("diagrams") or {}).get(kind)
    if existing and not regenerate:
        return {"kind": kind, "diagram": existing, "document": data}

    structure_backend, structure_model = llm_dispatcher.resolve_backend("structure")
    tag = f"{structure_backend}:{structure_model}"

    if kind == "mindmap":
        tree_diag = (data.get("diagrams") or {}).get("tree")
        if not tree_diag:
            raise HTTPException(status_code=409, detail="tree diagram missing; reconvert document")
        nodes, edges = mindmap_from_tree(tree_diag.get("nodes", []), tree_diag.get("edges", []))
        diagram = {"nodes": nodes, "edges": edges, "model": None}
    else:
        src = workspace / rel_path
        if not src.exists():
            raise HTTPException(status_code=404, detail=f"source missing: {rel_path}")
        doc_type = src.suffix.lower().lstrip(".")
        try:
            full_text = await load_text(src, doc_type)
        except HTTPException:
            raise
        try:
            flow_json = await flow_via_llm(full_text)
            nodes, edges, raw = flow_to_nodes_edges(flow_json)
            diagram = {"nodes": nodes, "edges": edges, "model": tag, "raw": raw}
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"LLM generation failed: {e}")

    updated = sidecar.set_diagram(workspace, rel_path, kind, diagram)
    return {"kind": kind, "diagram": updated["diagrams"][kind], "document": updated}


async def bulk_generate_diagrams(
    kinds: Optional[list[str]] = None,
    overwrite: bool = False,
    min_chars: Optional[int] = 200,
    convert_unconverted: bool = True,
) -> dict:
    workspace = require_workspace()

    if BULK_DIAGRAM_STATUS["running"]:
        raise HTTPException(status_code=409, detail="bulk diagram generation already running")

    requested_kinds = kinds or ["mindmap", "flow"]
    for kind in requested_kinds:
        if kind not in ("mindmap", "flow"):
            raise HTTPException(status_code=400, detail=f"invalid kind: {kind}")

    files = workspace_catalog_service.scan_workspace(workspace)
    md_stems = {
        f["rel_path"][:-3]
        for f in files
        if f["type"].lower() in ("md", "markdown") and f["rel_path"].endswith(".md")
    }
    dup_re = re.compile(r"^(?P<base>.+) \(\d+\)$")
    all_rel_paths = {f["rel_path"] for f in files}

    def is_duplicate(rel: str) -> bool:
        if "/" in rel:
            dirname, name = rel.rsplit("/", 1)
            prefix = dirname + "/"
        else:
            name = rel
            prefix = ""
        if "." not in name:
            return False
        stem, ext = name.rsplit(".", 1)
        match = dup_re.match(stem)
        if not match:
            return False
        original = f"{prefix}{match.group('base')}.{ext}"
        return original in all_rel_paths

    candidates: list[dict] = []
    for f in files:
        if f.get("is_moc"):
            continue
        doc_type = f["type"].lower()
        if doc_type not in DIAGRAM_CANDIDATE_TYPES:
            continue
        rel = f["rel_path"]
        if is_duplicate(rel):
            continue
        if doc_type not in ("md", "markdown"):
            stem = rel.rsplit(".", 1)[0]
            if stem in md_stems:
                continue
        candidates.append(f)

    structure_backend, structure_model = llm_dispatcher.resolve_backend("structure")
    tag = f"{structure_backend}:{structure_model}"

    failed: list[dict] = []
    generated = 0
    skipped_existing = 0

    BULK_DIAGRAM_STATUS.update({
        "running": True,
        "started_at": int(time.time()),
        "finished_at": 0,
        "files_total": len(candidates),
        "files_done": 0,
        "current_file": "",
        "current_kind": "",
        "generated": 0,
        "skipped_existing": 0,
        "failed": [],
        "last_action": "starting",
    })

    print(
        f"[bulk-diagram] starting — {len(candidates)} candidates, kinds={requested_kinds}",
        file=sys.stderr,
        flush=True,
    )

    try:
        for n, f in enumerate(candidates, start=1):
            rel = f["rel_path"]
            BULK_DIAGRAM_STATUS["current_file"] = rel
            BULK_DIAGRAM_STATUS["files_done"] = n - 1

            data = sidecar.load(workspace, rel)
            if data is None:
                if not convert_unconverted:
                    skipped_existing += 1
                    BULK_DIAGRAM_STATUS["skipped_existing"] = skipped_existing
                    continue
                BULK_DIAGRAM_STATUS["current_kind"] = "convert"
                BULK_DIAGRAM_STATUS["last_action"] = f"문서 분석 중: {rel}"
                print(f"[bulk-diagram] ({n}/{len(candidates)}) convert: {rel}", file=sys.stderr, flush=True)
                try:
                    await convert_document(rel)
                    generated += 1
                    BULK_DIAGRAM_STATUS["generated"] = generated
                    data = sidecar.load(workspace, rel)
                except Exception as e:
                    print(f"[bulk-diagram]   convert FAILED {rel}: {e}", file=sys.stderr, flush=True)
                    failed.append({"rel_path": rel, "error": f"convert: {getattr(e, 'detail', None) or repr(e)}"})
                    BULK_DIAGRAM_STATUS["failed"] = list(failed)
                    continue

            if data is None:
                continue

            existing_diagrams = data.get("diagrams") or {}

            if "mindmap" in requested_kinds:
                BULK_DIAGRAM_STATUS["current_kind"] = "mindmap"
                if existing_diagrams.get("mindmap") and not overwrite:
                    skipped_existing += 1
                    BULK_DIAGRAM_STATUS["skipped_existing"] = skipped_existing
                    BULK_DIAGRAM_STATUS["last_action"] = f"mindmap 이미 있음: {rel}"
                else:
                    tree_diag = existing_diagrams.get("tree") or {}
                    if tree_diag.get("nodes"):
                        try:
                            nodes, edges = mindmap_from_tree(tree_diag.get("nodes", []), tree_diag.get("edges", []))
                            sidecar.set_diagram(
                                workspace, rel, "mindmap",
                                {"nodes": nodes, "edges": edges, "model": None},
                            )
                            generated += 1
                            BULK_DIAGRAM_STATUS["generated"] = generated
                            BULK_DIAGRAM_STATUS["last_action"] = f"mindmap 생성: {rel}"
                            data = sidecar.load(workspace, rel) or data
                            existing_diagrams = data.get("diagrams") or {}
                        except Exception as e:
                            print(f"[bulk-diagram]   mindmap FAILED {rel}: {e}", file=sys.stderr, flush=True)
                            failed.append({"rel_path": rel, "error": f"mindmap: {getattr(e, 'detail', None) or repr(e)}"})
                            BULK_DIAGRAM_STATUS["failed"] = list(failed)

            if "flow" in requested_kinds:
                BULK_DIAGRAM_STATUS["current_kind"] = "flow"
                if existing_diagrams.get("flow") and not overwrite:
                    skipped_existing += 1
                    BULK_DIAGRAM_STATUS["skipped_existing"] = skipped_existing
                    BULK_DIAGRAM_STATUS["last_action"] = f"flow 이미 있음: {rel}"
                else:
                    src = workspace / rel
                    if not src.exists():
                        failed.append({"rel_path": rel, "error": "source file missing"})
                        BULK_DIAGRAM_STATUS["failed"] = list(failed)
                        continue
                    doc_type = src.suffix.lower().lstrip(".")
                    print(f"[bulk-diagram] ({n}/{len(candidates)}) flow: {rel}", file=sys.stderr, flush=True)
                    BULK_DIAGRAM_STATUS["last_action"] = f"flow 생성 중: {rel}"
                    try:
                        full_text = await load_text(src, doc_type)
                    except Exception as e:
                        failed.append({"rel_path": rel, "error": f"flow load: {getattr(e, 'detail', None) or repr(e)}"})
                        BULK_DIAGRAM_STATUS["failed"] = list(failed)
                        continue
                    if min_chars and len(full_text) < min_chars:
                        skipped_existing += 1
                        BULK_DIAGRAM_STATUS["skipped_existing"] = skipped_existing
                        BULK_DIAGRAM_STATUS["last_action"] = f"flow 본문 짧음, 스킵: {rel}"
                        continue
                    try:
                        flow_json = await asyncio.wait_for(
                            flow_via_llm(full_text), timeout=LLM_HARD_TIMEOUT_S,
                        )
                        nodes, edges, raw = flow_to_nodes_edges(flow_json)
                        sidecar.set_diagram(
                            workspace, rel, "flow",
                            {"nodes": nodes, "edges": edges, "model": tag, "raw": raw},
                        )
                        generated += 1
                        BULK_DIAGRAM_STATUS["generated"] = generated
                        BULK_DIAGRAM_STATUS["last_action"] = f"flow 생성: {rel}"
                    except asyncio.TimeoutError:
                        print(f"[bulk-diagram]   flow TIMEOUT {rel}", file=sys.stderr, flush=True)
                        failed.append({"rel_path": rel, "error": f"flow: timeout after {LLM_HARD_TIMEOUT_S:.0f}s"})
                        BULK_DIAGRAM_STATUS["failed"] = list(failed)
                    except Exception as e:
                        print(f"[bulk-diagram]   flow FAILED {rel}: {e}", file=sys.stderr, flush=True)
                        failed.append({"rel_path": rel, "error": f"flow: {getattr(e, 'detail', None) or repr(e)}"})
                        BULK_DIAGRAM_STATUS["failed"] = list(failed)

        BULK_DIAGRAM_STATUS["files_done"] = len(candidates)
        BULK_DIAGRAM_STATUS["last_action"] = "완료"
    finally:
        BULK_DIAGRAM_STATUS["running"] = False
        BULK_DIAGRAM_STATUS["finished_at"] = int(time.time())
        BULK_DIAGRAM_STATUS["current_file"] = ""
        BULK_DIAGRAM_STATUS["current_kind"] = ""

    return {
        "files_total": len(candidates),
        "generated": generated,
        "skipped_existing": skipped_existing,
        "failed": failed,
    }
