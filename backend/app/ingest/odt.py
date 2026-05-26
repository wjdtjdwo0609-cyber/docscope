"""ODT → (title, full_text, outline) using odfpy.

Extracts headings from style name (Heading 1..N) and runs the same nesting
helper as the DOCX ingest path."""

from pathlib import Path

from odf import teletype
from odf.opendocument import load
from odf.text import H, P


def ingest_odt(path: Path) -> tuple[str, str, list[dict]]:
    doc = load(str(path))

    title = path.stem
    try:
        meta = doc.meta
        for node in meta.getElementsByType(type("Title", (), {})) if meta else []:
            # odfpy API uses odf.meta.Title; keep loose
            t = teletype.extractText(node).strip()
            if t:
                title = t
                break
    except Exception:
        pass

    flat: list[dict] = []
    body_parts: list[str] = []

    # H elements carry outline-level; P elements are plain paragraphs
    for el in doc.text.childNodes:
        qname = getattr(el, "qname", None)
        if qname is None:
            continue
        tag = qname[1] if isinstance(qname, tuple) else str(qname)
        if tag == "h":
            text = teletype.extractText(el).strip()
            if not text:
                continue
            level = 1
            try:
                lvl = el.getAttribute("outlinelevel")
                if lvl:
                    level = max(1, min(6, int(lvl)))
            except Exception:
                pass
            flat.append({"title": text, "level": level})
            body_parts.append(("#" * level) + " " + text)
        elif tag == "p":
            text = teletype.extractText(el).strip()
            if text:
                body_parts.append(text)

    # fallback — some odt files store paragraphs differently
    if not body_parts:
        for el in doc.getElementsByType(H):
            text = teletype.extractText(el).strip()
            if not text:
                continue
            level = 1
            try:
                lvl = el.getAttribute("outlinelevel")
                if lvl:
                    level = max(1, min(6, int(lvl)))
            except Exception:
                pass
            flat.append({"title": text, "level": level})
            body_parts.append(("#" * level) + " " + text)
        for el in doc.getElementsByType(P):
            text = teletype.extractText(el).strip()
            if text:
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
