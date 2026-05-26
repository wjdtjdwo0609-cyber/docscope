"""Diagram generation tree-shape normalization rules."""


def sanitize_tree(node, fallback_title: str) -> dict:
    """Coerce arbitrary tree-ish data into DocScope's node schema."""
    if not isinstance(node, dict):
        return {"title": str(node) if node else fallback_title, "summary": "", "children": []}
    title = node.get("title") or fallback_title
    if not isinstance(title, str):
        title = str(title)
    summary = node.get("summary") or ""
    if not isinstance(summary, str):
        summary = str(summary)
    raw_kids = node.get("children") or []
    kids: list[dict] = []
    if isinstance(raw_kids, list):
        for k in raw_kids:
            if isinstance(k, str):
                if k.strip():
                    kids.append({"title": k.strip(), "summary": "", "children": []})
            elif isinstance(k, dict):
                kids.append(sanitize_tree(k, fallback_title))
    return {"title": title, "summary": summary, "children": kids}
