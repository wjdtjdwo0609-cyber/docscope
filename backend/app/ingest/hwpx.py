"""HWPX (2010+) → (title, full_text, outline).

HWPX is a ZIP of XML parts. We pull the body text out of each
`Contents/section*.xml`, flatten runs to plain text, and treat paragraphs
tagged with a heading style as H1/H2/... in the outline.

Tolerates missing / malformed parts — if structural info is absent we fall
back to plain paragraphs.
"""

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

# HWPX uses xmlns like:
#   hp  = http://www.hancom.co.kr/hwpml/2011/paragraph
#   hh  = http://www.hancom.co.kr/hwpml/2011/head
# We strip namespaces to keep things pragmatic.


_HEADING_STYLE_RE = re.compile(r"heading\s*-?\s*(\d+)", re.IGNORECASE)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _collect_text(elem: ET.Element) -> str:
    parts: list[str] = []
    for node in elem.iter():
        tag = _strip_ns(node.tag)
        # `t` is the run-text element; `lineBreak` and `tab` are whitespace
        if tag == "t" and node.text:
            parts.append(node.text)
        elif tag in ("lineBreak", "lineSegArray"):
            parts.append("\n")
        elif tag == "tab":
            parts.append("\t")
    return "".join(parts)


def _parse_header_styles(header_xml: bytes) -> dict[str, int]:
    """Read Contents/header.xml and build a map {style_id: heading_level}.

    A heading style is one whose `englishName` or `name` attribute contains
    "heading" (possibly followed by a digit). Missing header → empty map.
    """
    out: dict[str, int] = {}
    try:
        root = ET.fromstring(header_xml)
    except ET.ParseError:
        return out
    for node in root.iter():
        tag = _strip_ns(node.tag)
        if tag != "style":
            continue
        name = (node.get("englishName") or node.get("name") or "").strip()
        sid = node.get("id") or ""
        if not sid:
            continue
        m = _HEADING_STYLE_RE.search(name)
        if m:
            try:
                out[sid] = max(1, min(6, int(m.group(1))))
            except ValueError:
                out[sid] = 1
        elif name.lower().startswith("heading"):
            out[sid] = 1
    return out


def ingest_hwpx(path: Path) -> tuple[str, str, list[dict]]:
    flat: list[dict] = []
    body_parts: list[str] = []
    title = path.stem

    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()

        # optional header for style→heading resolution
        heading_styles: dict[str, int] = {}
        for candidate in ("Contents/header.xml",):
            if candidate in names:
                try:
                    heading_styles = _parse_header_styles(zf.read(candidate))
                except Exception:
                    heading_styles = {}
                break

        # optional summaryinfo for title
        try:
            if "Contents/summaryInfo.xml" in names:
                meta = ET.fromstring(zf.read("Contents/summaryInfo.xml"))
                for node in meta.iter():
                    if _strip_ns(node.tag) == "title" and (node.text or "").strip():
                        title = node.text.strip()
                        break
        except Exception:
            pass

        sections = sorted(n for n in names if re.match(r"Contents/section\d+\.xml$", n))
        for sec in sections:
            try:
                root = ET.fromstring(zf.read(sec))
            except ET.ParseError:
                continue
            for p in root.iter():
                if _strip_ns(p.tag) != "p":
                    continue
                text = _collect_text(p).strip()
                if not text:
                    continue
                style_id = p.get("paraPrIDRef") or p.get("styleIDRef") or ""
                level = heading_styles.get(style_id)
                if level:
                    flat.append({"title": text, "level": level})
                    body_parts.append(("#" * level) + " " + text)
                else:
                    body_parts.append(text)

    if flat and title == path.stem:
        title = flat[0]["title"]

    full_text = "\n\n".join(body_parts).strip()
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
