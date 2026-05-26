from ..llm.dispatcher import generate_json
from .prompts import TREE_SYSTEM, build_tree_prompt


def outline_to_tree(title: str, outline: list[dict]) -> dict:
    """Fast-path: convert markdown outline to the tree schema without LLM."""

    def convert(items: list[dict]) -> list[dict]:
        return [{"title": it["title"], "summary": "", "children": convert(it["children"])} for it in items]

    if len(outline) == 1 and outline[0]["title"] == title:
        return {"title": title, "summary": "", "children": convert(outline[0]["children"])}
    return {"title": title, "summary": "", "children": convert(outline)}


async def tree_via_llm(text: str) -> dict:
    prompt = build_tree_prompt(text)
    data = await generate_json("structure", prompt, system=TREE_SYSTEM, options={"temperature": 0.2})
    if "title" not in data or "children" not in data:
        raise ValueError(f"LLM returned malformed tree: keys={list(data.keys())}")
    return data
