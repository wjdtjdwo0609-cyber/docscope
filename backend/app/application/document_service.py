import asyncio
import hashlib
import time
from pathlib import Path
from typing import Optional

from fastapi import HTTPException

from ..analyze.structure import outline_to_tree, tree_via_llm
from ..diagram.tree import tree_to_nodes_edges
from ..contexts.diagram_generation.domain.tree_normalization import sanitize_tree
from ..contexts.document_ingestion.domain import document_types
from ..ingest.docx import ingest_docx
from ..ingest.docx_ocr import ocr_docx
from ..ingest.hwp import ingest_hwp
from ..ingest.hwpx import ingest_hwpx
from ..ingest.markdown import ingest_markdown
from ..ingest.ocr_verify import locate_source_docx, verify_docx_ocr
from ..ingest.odt import ingest_odt
from ..ingest.pdf import CACHE_DIR as PDF_CACHE_DIR
from ..ingest.pdf import ingest_pdf
from ..ingest.pptx import ingest_pptx
from ..ingest.rtf import ingest_rtf
from ..llm import dispatcher as llm_dispatcher
from ..storage import sidecar
from .workspace_service import require_workspace

STRUCTURED_INGESTS = {
    "docx": ingest_docx,
    "hwp": ingest_hwp,
    "hwpx": ingest_hwpx,
    "odt": ingest_odt,
    "pptx": ingest_pptx,
    "rtf": ingest_rtf,
}
EXPORTABLE_TYPES = set(STRUCTURED_INGESTS.keys()) | {"pdf"}
DIAGRAM_CANDIDATE_TYPES = document_types.MARKDOWN_TYPES | EXPORTABLE_TYPES
LLM_HARD_TIMEOUT_S = 240.0


def open_document(rel_path: str) -> dict:
    workspace = require_workspace()
    data = sidecar.load(workspace, rel_path)
    if data is None:
        raise HTTPException(status_code=404, detail="document not converted yet")
    return data


async def ingest_with_ocr_fallback(src: Path, doc_type: str) -> tuple[str, str, list[dict]]:
    if doc_type in STRUCTURED_INGESTS:
        title, full_text, outline = STRUCTURED_INGESTS[doc_type](src)
        if doc_type == "docx" and not (full_text or "").strip():
            return await ocr_docx(src)
        return title, full_text, outline
    if doc_type == "pdf":
        title, full_text = await ingest_pdf(src)
        return title, full_text, []
    raise HTTPException(status_code=400, detail=f"unsupported type: {doc_type}")


async def try_tree_via_llm(text: str, fallback_title: str) -> dict:
    try:
        raw = await asyncio.wait_for(tree_via_llm(text), timeout=LLM_HARD_TIMEOUT_S)
        return sanitize_tree(raw, fallback_title)
    except Exception:
        return {"title": fallback_title, "summary": "", "children": []}


async def extract_text_and_tree(src: Path, doc_type: str) -> tuple[str, str, dict]:
    if doc_type in document_types.MARKDOWN_TYPES:
        title, full_text, outline = ingest_markdown(src)
        tree = outline_to_tree(title, outline) if outline else {"title": title, "summary": "", "children": []}
        if not tree["children"] and full_text.strip():
            tree = await try_tree_via_llm(full_text, title)
        return title, full_text, tree

    if doc_type not in EXPORTABLE_TYPES:
        raise HTTPException(status_code=400, detail=f"unsupported type: {doc_type}")

    title, full_text, outline = await ingest_with_ocr_fallback(src, doc_type)
    tree = outline_to_tree(title, outline) if outline else {"title": title, "summary": "", "children": []}
    if not tree["children"] and full_text.strip():
        tree = await try_tree_via_llm(full_text, title)
    return title, full_text, tree


async def load_text(src: Path, doc_type: str) -> str:
    if doc_type in document_types.MARKDOWN_TYPES:
        _title, full_text, _outline = ingest_markdown(src)
        return full_text
    if doc_type in EXPORTABLE_TYPES:
        _title, full_text, _outline = await ingest_with_ocr_fallback(src, doc_type)
        return full_text
    raise HTTPException(status_code=400, detail=f"unsupported type: {doc_type}")


def export_to_md(src: Path, title: str, full_text: str) -> Optional[Path]:
    target = src.with_suffix(".md")
    if target.exists():
        return None
    header = f"# {title}\n\n" if title and not full_text.lstrip().startswith("#") else ""
    body = full_text.strip() + "\n"
    try:
        target.write_text(header + body, encoding="utf-8")
    except OSError:
        return None
    return target


async def convert_document(rel_path: str) -> dict:
    workspace = require_workspace()
    src = workspace / rel_path
    if not src.exists():
        raise HTTPException(status_code=404, detail=f"source missing: {rel_path}")

    doc_type = src.suffix.lower().lstrip(".")
    structure_backend, structure_model = llm_dispatcher.resolve_backend("structure")
    ocr_backend, ocr_model = llm_dispatcher.resolve_backend("ocr")

    existing = sidecar.load(workspace, rel_path) or {}
    preserved_memos = existing.get("node_memos") or {}
    preserved_highlights = existing.get("highlights") or []

    title, full_text, tree_json = await extract_text_and_tree(src, doc_type)
    nodes, edges = tree_to_nodes_edges(tree_json)

    exported_md_rel: Optional[str] = None
    if doc_type in EXPORTABLE_TYPES and full_text.strip():
        exported = export_to_md(src, title, full_text)
        if exported is not None:
            try:
                exported_md_rel = exported.relative_to(workspace).as_posix()
            except ValueError:
                exported_md_rel = exported.name

    now = int(time.time())
    data = {
        "version": sidecar.SCHEMA_VERSION,
        "source": rel_path,
        "source_name": src.name,
        "type": doc_type,
        "title": title,
        "ingested_at": now,
        "updated_at": now,
        "models": {
            "structure": structure_model,
            "structure_backend": structure_backend,
            "ocr": ocr_model,
            "ocr_backend": ocr_backend,
        },
        "tree_json": tree_json,
        "diagrams": {
            "tree": {
                "nodes": nodes,
                "edges": edges,
                "generated_at": now,
                "model": f"{structure_backend}:{structure_model}",
            },
        },
        "active_diagram": existing.get("active_diagram", "tree"),
        "node_memos": preserved_memos,
        "highlights": preserved_highlights,
    }
    sidecar.save(workspace, rel_path, data)
    if exported_md_rel:
        data["exported_md"] = exported_md_rel
    return data


def delete_document(rel_path: str) -> dict:
    workspace = require_workspace()
    sidecar.delete(workspace, rel_path)
    return {"ok": True}


async def verify_ocr(rel_path: str, sample_size: Optional[int] = 5) -> dict:
    workspace = require_workspace()
    docx = locate_source_docx(workspace, rel_path)
    if docx is None:
        raise HTTPException(
            status_code=404,
            detail="source .docx not found (OCR verify is docx-only for now)",
        )

    md_path = workspace / rel_path
    if md_path.suffix.lower() == ".docx":
        md_path = md_path.with_suffix(".md")

    if not md_path.exists():
        raise HTTPException(
            status_code=409,
            detail=f"no .md to verify — convert the docx first: {md_path.name}",
        )

    md_text = md_path.read_text(encoding="utf-8", errors="ignore")
    try:
        report = await verify_docx_ocr(docx, md_text, sample_size=sample_size)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"OCR verify failed: {e}")
    return {
        "docx_rel_path": docx.relative_to(workspace).as_posix(),
        "md_rel_path": md_path.relative_to(workspace).as_posix(),
        **report,
    }


def set_active_diagram(rel_path: str, kind: str) -> dict:
    workspace = require_workspace()
    try:
        return sidecar.set_active_diagram(workspace, rel_path, kind)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="document not converted")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


def document_source(rel_path: str) -> dict:
    workspace = require_workspace()
    src = workspace / rel_path
    if not src.exists():
        raise HTTPException(status_code=404, detail="source missing")

    doc_type = src.suffix.lower().lstrip(".")
    if doc_type in document_types.MARKDOWN_TYPES:
        return {
            "type": doc_type,
            "content": src.read_text(encoding="utf-8"),
            "render_as": "markdown" if doc_type != "txt" else "text",
        }
    if doc_type in STRUCTURED_INGESTS:
        _title, full_text, _outline = STRUCTURED_INGESTS[doc_type](src)
        return {"type": doc_type, "content": full_text, "render_as": "markdown"}
    if doc_type == "pdf":
        digest = hashlib.md5(src.read_bytes()).hexdigest()
        cache_path = PDF_CACHE_DIR / f"{digest}.txt"
        if cache_path.exists():
            return {"type": "pdf", "content": cache_path.read_text(encoding="utf-8"), "render_as": "text"}
        raise HTTPException(status_code=409, detail="PDF not converted yet")
    raise HTTPException(status_code=400, detail=f"unsupported type: {doc_type}")
