from pathlib import Path

from markdown_it import MarkdownIt

_md = MarkdownIt()


def ingest_markdown(path: Path) -> tuple[str, str, list[dict]]:
    """Return (title, full_text, outline). Outline is a nested list of
    {title, level, children}."""
    text = path.read_text(encoding="utf-8")
    tokens = _md.parse(text)

    flat: list[dict] = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t.type == "heading_open":
            level = int(t.tag[1])
            inline = tokens[i + 1] if i + 1 < len(tokens) else None
            label = inline.content.strip() if inline and inline.type == "inline" else ""
            if label:
                flat.append({"title": label, "level": level})
            i += 3
            continue
        i += 1

    title = flat[0]["title"] if flat else path.stem
    outline = _nest(flat)
    return title, text, outline


def _nest(flat: list[dict]) -> list[dict]:
    """Convert flat (level-annotated) heading list to nested tree."""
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
