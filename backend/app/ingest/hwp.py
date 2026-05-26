"""HWP5 (한글 2000~2010 binary) → (title, full_text, outline) via pyhwp.

pyhwp gives plain text out of the binary OLE blob; HWP5 doesn't carry
portable structural heading information, so we run the same line-based
heading heuristic as the RTF ingest to fish out a shallow outline.

For the newer XML-based .hwpx, see :mod:`app.ingest.hwpx`.
"""

import io
import re
from contextlib import closing
from pathlib import Path

from hwp5.hwp5txt import TextTransform
from hwp5.xmlmodel import Hwp5File

_CAP_RE = re.compile(r"^[A-Z0-9\s\-:]+$")


def _heading_guess(line: str) -> tuple[bool, int]:
    if line.endswith(":") and len(line) <= 80 and line.count(" ") <= 8:
        return True, 2
    if len(line) <= 60 and _CAP_RE.match(line) and any(c.isalpha() for c in line):
        return True, 1
    if re.match(r"^[0-9IVXLC]+[.)]\s+.+", line) and len(line) <= 100:
        return True, 2
    return False, 0


def ingest_hwp(path: Path) -> tuple[str, str, list[dict]]:
    text_transform = TextTransform()
    transform = text_transform.transform_hwp5_to_text

    buf = io.BytesIO()
    with closing(Hwp5File(str(path))) as hwp:
        # pyhwp writes UTF-8 bytes to the destination
        transform(hwp, buf)
    plain = buf.getvalue().decode("utf-8", errors="ignore")

    lines = [ln.rstrip() for ln in plain.splitlines()]
    flat: list[dict] = []
    body_parts: list[str] = []
    title = path.stem
    seen_title = False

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
            cleaned = s.rstrip(":.")
            flat.append({"title": cleaned, "level": level})
            body_parts.append(("#" * level) + " " + cleaned)
        else:
            body_parts.append(s)

    full_text = "\n".join(body_parts).strip()
    outline = _nest(flat)
    return title, full_text, outline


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
