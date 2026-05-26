"""DOCX → (title, full_text, outline) using python-docx.

Heading level comes from paragraph style (Heading 1..6). Outline is fed
straight into the existing markdown fast-path so DOCX gets the same no-LLM
tree when the document is well-structured."""

from pathlib import Path

from docx import Document


def ingest_docx(path: Path) -> tuple[str, str, list[dict]]:
    doc = Document(path)
    title = (doc.core_properties.title or path.stem).strip() or path.stem

    flat: list[dict] = []
    body_parts: list[str] = []
    for para in doc.paragraphs:
        text = (para.text or "").strip()
        style_name = (para.style.name or "") if para.style else ""
        if style_name.startswith("Heading"):
            try:
                level = int(style_name.replace("Heading", "").strip())
            except ValueError:
                level = 1
            level = max(1, min(6, level))
            if text:
                flat.append({"title": text, "level": level})
                body_parts.append(("#" * level) + " " + text)
        elif text:
            body_parts.append(text)

    if flat and not title.strip():
        title = flat[0]["title"]

    full_text = "\n\n".join(body_parts)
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
