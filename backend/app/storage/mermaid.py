"""Render a DocScope document JSON to a human-readable markdown file
with an embedded Mermaid diagram block. Written next to the original
document so GitHub / Obsidian / VS Code preview can render it."""

import re
import time
from typing import Optional


def _mermaid_escape(label: str) -> str:
    s = label.replace("\\", "\\\\").replace('"', '\\"')
    s = s.replace("\n", " ").replace("\r", " ")
    return s.strip() or "·"


def _short_id(node_id: str) -> str:
    return "n_" + node_id.replace("-", "")[:8]


_WIKILINK_BAD = re.compile(r"[\[\]#|^]")


def _wikilink(label: str) -> str:
    """Wrap a label as an Obsidian [[wikilink]]. Strips characters that would
    break the wikilink syntax ([, ], #, |, ^)."""
    clean = _WIKILINK_BAD.sub("", (label or "").strip()) or "·"
    return f"[[{clean}]]"


def render(
    *,
    title: str,
    source: str,
    nodes: list[dict],
    edges: list[dict],
    node_memos: Optional[dict[str, dict]] = None,
    model: Optional[str] = None,
    direction: str = "LR",
) -> str:
    node_memos = node_memos or {}
    gen_ts = time.strftime("%Y-%m-%d %H:%M")
    lines: list[str] = []

    lines.append("<!--")
    lines.append("  DocScope auto-generated structure diagram")
    lines.append(f"  Source: {source}")
    if model:
        lines.append(f"  Model: {model}")
    lines.append(f"  Generated: {gen_ts}")
    lines.append(f"  App state lives in .docscope/{source}.json — this file is regenerated on save.")
    lines.append("-->")
    lines.append("")
    lines.append(f"# {title}")
    lines.append("")
    lines.append("## 구조")
    lines.append("")
    lines.append("```mermaid")
    lines.append(f"graph {direction}")

    id_map = {n["id"]: _short_id(n["id"]) for n in nodes}
    for n in nodes:
        lines.append(f'  {id_map[n["id"]]}["{_mermaid_escape(n["label"])}"]')
    for e in edges:
        src = id_map.get(e["source_id"])
        dst = id_map.get(e["target_id"])
        if src and dst:
            lines.append(f"  {src} --> {dst}")
    lines.append("```")
    lines.append("")

    memoed = [n for n in nodes if (node_memos.get(n["id"]) or {}).get("content", "").strip()]
    if memoed:
        lines.append("## 메모")
        lines.append("")
        for n in memoed:
            memo = node_memos[n["id"]]
            # heading becomes a wikilink — Obsidian's graph view picks up these
            # references and connects related documents automatically.
            lines.append(f"### {_wikilink(n['label'])}")
            lines.append("")
            lines.append(memo["content"].rstrip())
            lines.append("")

    # Also emit a compact "관련 개념" list with wikilinks for every tree node
    # label so Obsidian can build a graph even before the user writes memos.
    if nodes:
        lines.append("## 관련 개념")
        lines.append("")
        seen: set[str] = set()
        for n in nodes:
            label = (n.get("label") or "").strip()
            if not label or label in seen:
                continue
            seen.add(label)
            lines.append(f"- {_wikilink(label)}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
