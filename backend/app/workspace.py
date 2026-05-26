"""Compatibility adapter for workspace catalog scanning."""

from .contexts.workspace_catalog.application.workspace_catalog_service import scan_workspace as scan

__all__ = ["scan"]
