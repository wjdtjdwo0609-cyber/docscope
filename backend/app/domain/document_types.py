"""Compatibility adapter for document ingestion type rules."""

from ..contexts.document_ingestion.domain.document_types import (
    DIAGRAM_CANDIDATE_TYPES,
    EXPORTABLE_TYPES,
    MARKDOWN_TYPES,
)

__all__ = ["MARKDOWN_TYPES", "EXPORTABLE_TYPES", "DIAGRAM_CANDIDATE_TYPES"]
