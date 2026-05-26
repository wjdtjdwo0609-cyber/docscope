"""Knowledge annotation domain rules."""

from .markup import extract_tags, extract_wikilinks
from .wikilinks import rewrite_wikilinks

__all__ = ["extract_tags", "extract_wikilinks", "rewrite_wikilinks"]
