"""Workspace catalog rules.

Workspace = a folder the user opened. We recursively scan it for supported
documents and hand that list to the sidebar.
"""

from pathlib import Path

SIDECAR_DIR = ".docscope"
MD_SUFFIX = ".docscope.md"

SUPPORTED_EXTS = {
    ".pdf",
    ".md", ".markdown", ".txt",
    ".docx",
    ".hwp", ".hwpx",
    ".pptx",
    ".rtf",
    ".odt",
}
IGNORE_DIRS = {
    SIDECAR_DIR,
    ".git",
    ".svn",
    ".hg",
    "node_modules",
    "__pycache__",
    ".venv",
    ".venv_mac",
    ".next",
    ".turbo",
    ".cache",
    "dist",
    "build",
    "target",
}


def scan(root: Path, converted_paths: set[str] | None = None) -> list[dict]:
    """Return a list of supported files with rel_path, type, size, converted flag.

    rel_path always uses forward slashes (canonical across platforms)."""
    if not root.exists() or not root.is_dir():
        return []

    converted_posix = {c.replace("\\", "/") for c in (converted_paths or set())}

    out: list[dict] = []
    _walk(root, root, out, converted_posix)
    out.sort(key=lambda d: d["rel_path"].lower())
    return out


def _walk(root: Path, current: Path, out: list[dict], converted: set[str]) -> None:
    try:
        entries = sorted(current.iterdir())
    except (PermissionError, OSError):
        return
    for entry in entries:
        name = entry.name
        if name.startswith("."):
            # hidden files except we still recurse into non-dot folders
            if entry.is_dir():
                continue
            # skip hidden files like .DS_Store
            continue
        if entry.is_dir():
            if name in IGNORE_DIRS:
                continue
            _walk(root, entry, out, converted)
            continue
        if not entry.is_file():
            continue
        # skip our own auto-generated sidecar markdown
        if name.endswith(MD_SUFFIX):
            continue
        ext = entry.suffix.lower()
        if ext not in SUPPORTED_EXTS:
            continue
        rel = entry.relative_to(root).as_posix()
        try:
            size = entry.stat().st_size
        except OSError:
            size = 0
        is_moc = name.lower().endswith(".moc.md")
        out.append(
            {
                "rel_path": rel,
                "type": "moc" if is_moc else ext.lstrip("."),
                "size": size,
                "converted": rel in converted,
                "is_moc": is_moc,
            }
        )
