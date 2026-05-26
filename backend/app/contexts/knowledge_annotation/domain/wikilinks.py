"""Knowledge annotation wikilink rules."""

import re

WIKI_RE = re.compile(r"\[\[([^\[\]\n]+?)\]\]")


def rewrite_wikilinks(text: str, old_canon: str, new_label: str) -> tuple[str, int]:
    """Rewrite wikilinks to a renamed node, preserving optional aliases."""
    count = 0

    def sub(m: "re.Match[str]") -> str:
        nonlocal count
        raw = m.group(1)
        target, *rest = raw.split("|", 1)
        if target.strip().lower() == old_canon:
            count += 1
            return "[[" + new_label + ("|" + rest[0] if rest else "") + "]]"
        return m.group(0)

    return WIKI_RE.sub(sub, text), count
