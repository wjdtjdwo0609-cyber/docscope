"""RTF → (title, full_text, outline) using striprtf.

RTF doesn't carry structural heading information in a portable way, so we
strip to plain text and run a lightweight line-based heading heuristic
(short trailing-colon lines, ALL-CAPS lines) to fish out a shallow outline.
"""

import re
from pathlib import Path

from striprtf.striprtf import rtf_to_text


def ingest_rtf(path: Path) -> tuple[str, str, list[dict]]:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    try:
        plain = rtf_to_text(raw, errors="ignore")
    except Exception:
        plain = rtf_to_text(raw)

    lines = [ln.rstrip() for ln in plain.splitlines()]
    flat: list[dict] = []
    body_parts: list[str] = []
    seen_title = False
    title = path.stem

    for ln in lines:
        s = ln.strip()
        if not s:
            body_parts.append("")
            continue
        is_heading, level = _heading_guess(s)
        if is_heading:
            if not seen_title and level == 1:
                title = s.rstrip(":.")
                seen_title = True
            flat.append({"title": s.rstrip(":."), "level": level})
            body_parts.append(("#" * level) + " " + s.rstrip(":."))
        else:
            body_parts.append(s)

    full_text = "\n".join(body_parts).strip()
    outline = _nest(flat)
    return title, full_text, outline


_CAP_RE = re.compile(r"^[A-Z0-9\s\-:]+$")


def _heading_guess(line: str) -> tuple[bool, int]:
    # short line ending in a colon → likely a section heading
    if line.endswith(":") and len(line) <= 80 and line.count(" ") <= 8:
        return True, 2
    # short ALL-CAPS line → likely a chapter
    if len(line) <= 60 and _CAP_RE.match(line) and any(c.isalpha() for c in line):
        return True, 1
    # numbered section like "1.", "2.3", "III."
    if re.match(r"^[0-9IVXLC]+[.)]\s+.+", line) and len(line) <= 100:
        return True, 2
    return False, 0


def _nest(flat: list[dict]) -> list[dict]:
    root: list[dict] = []
    stack: list[tuple[int, list[dict]]] = [(0, root)]
    for item in flat:
        node = {"title": item["title"], "level": item["level"], "children": []}
        while stack and stack[-1][0] >= item["level"]:
            stack.pop()
        parent_children = stack[-1][1] if stack else root
        parent_children.append(node)
        stack.append((item["level"], node["children"]))
    return root
