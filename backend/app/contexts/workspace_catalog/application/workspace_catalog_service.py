"""Application service for workspace file catalog projection."""

from pathlib import Path

from ....storage import sidecar
from ..domain import file_catalog


def scan_workspace(root: Path) -> list[dict]:
    return file_catalog.scan(root, converted_paths=sidecar.list_converted(root))
