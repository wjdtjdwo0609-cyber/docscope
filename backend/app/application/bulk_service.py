import sys
import time

from fastapi import HTTPException

from ..contexts.workspace_catalog.application import workspace_catalog_service
from ..state import BULK_STATUS
from .document_service import EXPORTABLE_TYPES, export_to_md, ingest_with_ocr_fallback
from .workspace_service import describe_workspace, require_workspace


def bulk_export_status() -> dict:
    return dict(BULK_STATUS)


async def bulk_export_md(include_pdf: bool = False, overwrite: bool = False) -> dict:
    workspace = require_workspace()

    if BULK_STATUS["running"]:
        raise HTTPException(status_code=409, detail="bulk export already running")

    results: dict = {
        "scanned": 0,
        "exported": 0,
        "skipped_existing": 0,
        "skipped_empty": 0,
        "failed": [],
    }
    exported_paths: list[str] = []

    files = workspace_catalog_service.scan_workspace(workspace)
    convertible = [
        f for f in files
        if f["type"].lower() in EXPORTABLE_TYPES
        and (include_pdf or f["type"].lower() != "pdf")
    ]

    BULK_STATUS.update({
        "running": True,
        "started_at": int(time.time()),
        "finished_at": 0,
        "files_total": len(convertible),
        "files_done": 0,
        "current_file": "",
        "current_image": 0,
        "current_image_total": 0,
        "exported": 0,
        "skipped_existing": 0,
        "skipped_empty": 0,
        "failed": [],
        "exported_paths": [],
        "last_action": "starting",
    })

    print(f"[bulk-export] starting — {len(convertible)} convertible files", file=sys.stderr, flush=True)

    try:
        for n, f in enumerate(convertible, start=1):
            doc_type = f["type"].lower()
            results["scanned"] += 1

            rel = f["rel_path"]
            BULK_STATUS["current_file"] = rel
            BULK_STATUS["current_image"] = 0
            BULK_STATUS["current_image_total"] = 0
            BULK_STATUS["files_done"] = n - 1

            src = workspace / rel
            target = src.with_suffix(".md")
            if target.exists() and not overwrite:
                results["skipped_existing"] += 1
                BULK_STATUS["skipped_existing"] = results["skipped_existing"]
                BULK_STATUS["last_action"] = f"기존 .md 건너뜀: {rel}"
                continue

            print(f"[bulk-export] ({n}/{len(convertible)}) {rel}", file=sys.stderr, flush=True)
            BULK_STATUS["last_action"] = f"변환 중: {rel}"
            try:
                title, full_text, _outline = await ingest_with_ocr_fallback(src, doc_type)
            except Exception as e:
                print(f"[bulk-export]   FAILED {rel}: {e}", file=sys.stderr, flush=True)
                results["failed"].append({"rel_path": rel, "error": str(e)})
                BULK_STATUS["failed"] = list(results["failed"])
                BULK_STATUS["last_action"] = f"실패: {rel}"
                continue

            if not (full_text or "").strip():
                results["skipped_empty"] += 1
                BULK_STATUS["skipped_empty"] = results["skipped_empty"]
                BULK_STATUS["last_action"] = f"본문 없음: {rel}"
                continue

            if overwrite and target.exists():
                try:
                    target.unlink()
                except OSError:
                    pass

            written = export_to_md(src, title, full_text)
            if written is None:
                results["skipped_existing"] += 1
                BULK_STATUS["skipped_existing"] = results["skipped_existing"]
            else:
                results["exported"] += 1
                BULK_STATUS["exported"] = results["exported"]
                try:
                    rp = written.relative_to(workspace).as_posix()
                except ValueError:
                    rp = written.name
                exported_paths.append(rp)
                BULK_STATUS["exported_paths"] = list(exported_paths)
                BULK_STATUS["last_action"] = f"신규 변환: {rp}"

        BULK_STATUS["files_done"] = len(convertible)
        BULK_STATUS["last_action"] = "완료"
    finally:
        BULK_STATUS["running"] = False
        BULK_STATUS["finished_at"] = int(time.time())
        BULK_STATUS["current_file"] = ""

    return {
        **results,
        "exported_paths": exported_paths,
        "workspace": describe_workspace(workspace),
    }
