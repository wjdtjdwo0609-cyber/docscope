"""Compatibility adapter for knowledge annotation markup rules."""

from .contexts.knowledge_annotation.domain.markup import extract_tags, extract_wikilinks

__all__ = ["extract_tags", "extract_wikilinks"]
