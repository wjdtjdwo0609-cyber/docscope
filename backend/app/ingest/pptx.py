"""PPTX → (title, full_text, outline) using python-pptx.

Each slide becomes an H1 heading (slide title or "Slide N"). All text placeholders
on a slide — including content body, notes, and tables — are collected as body.
"""

from pathlib import Path

from pptx import Presentation
from pptx.util import Emu  # noqa: F401  (forced import so distutils-free env works)


def ingest_pptx(path: Path) -> tuple[str, str, list[dict]]:
    pres = Presentation(str(path))
    try:
        core = pres.core_properties
        title = (core.title or path.stem).strip() or path.stem
    except Exception:
        title = path.stem

    flat: list[dict] = []
    body_parts: list[str] = []

    for i, slide in enumerate(pres.slides, start=1):
        slide_title = ""
        # try to pull the slide's actual title placeholder first
        try:
            if slide.shapes.title and slide.shapes.title.has_text_frame:
                slide_title = (slide.shapes.title.text_frame.text or "").strip()
        except Exception:
            slide_title = ""
        if not slide_title:
            slide_title = f"Slide {i}"

        flat.append({"title": slide_title, "level": 1})
        body_parts.append(f"# {slide_title}")

        for shape in slide.shapes:
            try:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        text = "".join(run.text for run in para.runs).strip()
                        if not text:
                            continue
                        # skip the title we already emitted as H1
                        if text == slide_title:
                            continue
                        # indent deeper bullet levels so they survive in markdown
                        level = max(0, int(para.level or 0))
                        prefix = ("  " * level) + "- "
                        body_parts.append(prefix + text)
                elif shape.has_table:
                    for row in shape.table.rows:
                        cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                        body_parts.append("| " + " | ".join(cells) + " |")
            except Exception:
                continue

        # slide notes
        try:
            if slide.has_notes_slide:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    body_parts.append("")
                    body_parts.append(f"> **노트**: {notes}")
        except Exception:
            pass

        body_parts.append("")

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
