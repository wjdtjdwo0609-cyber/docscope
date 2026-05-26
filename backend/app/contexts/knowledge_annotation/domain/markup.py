"""Knowledge annotation markup rules.

Rules:
- `#tag` — ascii word chars, digits, underscores, hyphens, and Korean (가-힣)
- Multiword tags via `#foo-bar` (hyphen) or `#foo_bar` (underscore)
- Skip `#` inside code blocks / inline code (naïve heuristic: ignore lines
  starting with 4+ spaces or inside triple-backtick blocks)
- Skip markdown headings (`# Title`, `## Sub`) — a tag needs a word char right
  after `#`, without a leading space preceding it except at start-of-line
"""

from __future__ import annotations

import re

# allow Hangul + ASCII word/digit/hyphen/underscore, 2+ chars
_TAG_RE = re.compile(r"(?:(?<=\s)|(?<=^))#([0-9A-Za-z_가-힣][0-9A-Za-z_\-가-힣]{1,})", re.UNICODE)


_WIKILINK_RE = re.compile(r"\[\[([^\[\]\n]+?)\]\]")


def extract_wikilinks(text: str) -> list[str]:
    """Return ordered, deduped wikilink targets from text ([[foo]] → 'foo')."""
    if not text:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for m in _WIKILINK_RE.finditer(text):
        raw = m.group(1).strip()
        if not raw:
            continue
        # wikilinks often use `[[Label|alias]]` — take the target only
        target = raw.split("|", 1)[0].strip()
        if not target:
            continue
        canon = target.lower()
        if canon in seen:
            continue
        seen.add(canon)
        out.append(target)
    return out


def extract_tags(text: str) -> list[str]:
    """Return a list of unique, order-preserving tags found in *text*.

    Removes tags inside fenced code blocks."""
    if not text:
        return []

    # strip fenced code blocks ```...``` / ~~~...~~~
    cleaned: list[str] = []
    in_fence = False
    fence_mark = ""
    for line in text.splitlines():
        stripped = line.lstrip()
        if in_fence:
            if stripped.startswith(fence_mark):
                in_fence = False
                fence_mark = ""
            continue
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = True
            fence_mark = stripped[:3]
            continue
        # skip markdown headings (start with # followed by space)
        if re.match(r"^#{1,6}\s", stripped):
            continue
        cleaned.append(line)

    joined = "\n".join(cleaned)
    seen: set[str] = set()
    out: list[str] = []
    for m in _TAG_RE.finditer(joined):
        tag = m.group(1)
        canon = tag.lower()
        if canon in seen:
            continue
        seen.add(canon)
        out.append(tag)
    return out
