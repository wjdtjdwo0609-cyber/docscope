"""Shared in-memory progress state for long-running operations.

Currently only used for the bulk-export pipeline so the frontend can poll
`/workspace/bulk-export-status` and show live progress while OCR walks the
workspace. Single-process, single-event-loop assumption — fine for our
sidecar backend, would need locking for multi-worker.
"""

BULK_STATUS: dict = {
    "running": False,
    "started_at": 0,
    "finished_at": 0,
    "files_total": 0,
    "files_done": 0,
    "current_file": "",
    "current_image": 0,
    "current_image_total": 0,
    "exported": 0,
    "skipped_existing": 0,
    "skipped_empty": 0,
    "failed": [],
    "exported_paths": [],
    "last_action": "",
}


BULK_DIAGRAM_STATUS: dict = {
    "running": False,
    "started_at": 0,
    "finished_at": 0,
    "files_total": 0,
    "files_done": 0,
    "current_file": "",
    "current_kind": "",        # "mindmap" | "flow"
    "generated": 0,             # newly created diagrams
    "skipped_existing": 0,      # diagrams that already existed
    "failed": [],
    "last_action": "",
}
