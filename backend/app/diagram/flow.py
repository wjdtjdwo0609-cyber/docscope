"""Flowchart — LLM extracts linear steps + decision branches, TB layout."""

import uuid
from collections import defaultdict, deque
from typing import Optional

from ..llm.dispatcher import generate_json

SYSTEM = (
    "You extract procedural flowcharts from documents. "
    "Output ONLY a JSON object matching the user's schema. Respond in the document's language."
)

USER_TEMPLATE = """Analyze the following document and return a JSON flowchart of its procedure.

Schema:
{{
  "steps": [
    {{"id": "s1", "label": "...", "kind": "start" | "step" | "decision" | "end"}}
  ],
  "edges": [
    {{"from": "s1", "to": "s2", "label": "optional (yes/no/condition)"}}
  ]
}}

Rules:
- If the document describes a procedure or sequence, model it as steps + edges.
- If the document is NOT procedural, return a trivial flow:
  {{"steps": [{{"id": "s1", "label": "<document title>", "kind": "start"}}], "edges": []}}
- IDs: short strings like s1, s2, s3.
- Keep labels concise (max 10 words).
- Use "decision" for conditional branches; edges from a decision should use "label" (yes/no/etc).
- At most ~20 steps.

DOCUMENT:
{text}
"""


NODE_W = 200
NODE_H = 80
X_GAP = 60
Y_GAP = 70


async def flow_via_llm(text: str) -> dict:
    snippet = text if len(text) <= 40000 else text[:40000] + "\n\n[truncated]"
    data = await generate_json(
        "structure", USER_TEMPLATE.format(text=snippet), system=SYSTEM, options={"temperature": 0.2}
    )
    if "steps" not in data:
        raise ValueError("LLM flow output missing 'steps'")
    data.setdefault("edges", [])
    return data


def flow_to_nodes_edges(flow: dict) -> tuple[list[dict], list[dict], dict]:
    """Convert the LLM-produced flow JSON to DocScope nodes/edges with
    level-based top-to-bottom layout. Also returns the original flow JSON so
    it can be cached on the document for regeneration/editing later."""
    steps = flow.get("steps") or []
    raw_edges = flow.get("edges") or []

    # map LLM ids -> uuid (stable for memos/positions)
    id_map = {s["id"]: str(uuid.uuid4()) for s in steps}

    # assign depth level via BFS from roots (steps with no incoming edge)
    incoming: dict[str, list[str]] = defaultdict(list)
    outgoing: dict[str, list[tuple[str, Optional[str]]]] = defaultdict(list)
    for e in raw_edges:
        a, b = e.get("from"), e.get("to")
        if a in id_map and b in id_map:
            incoming[b].append(a)
            outgoing[a].append((b, e.get("label")))

    roots = [s["id"] for s in steps if not incoming[s["id"]]] or [steps[0]["id"]] if steps else []
    levels: dict[str, int] = {}
    q: deque[tuple[str, int]] = deque((r, 0) for r in roots)
    while q:
        sid, lvl = q.popleft()
        if sid in levels and levels[sid] >= lvl:
            continue
        levels[sid] = lvl
        for (nxt, _) in outgoing[sid]:
            q.append((nxt, lvl + 1))
    for s in steps:
        levels.setdefault(s["id"], 0)

    by_level: dict[int, list[str]] = defaultdict(list)
    for sid, lvl in levels.items():
        by_level[lvl].append(sid)

    nodes: list[dict] = []
    for lvl, ids in by_level.items():
        total_w = len(ids) * NODE_W + (len(ids) - 1) * X_GAP
        x_start = -total_w / 2
        for i, sid in enumerate(ids):
            step = next((s for s in steps if s["id"] == sid), None)
            if step is None:
                continue
            nodes.append(
                {
                    "id": id_map[sid],
                    "parent_id": None,
                    "label": step.get("label", ""),
                    "summary": "",
                    "kind": step.get("kind", "step"),
                    "x": x_start + i * (NODE_W + X_GAP),
                    "y": lvl * (NODE_H + Y_GAP),
                }
            )

    edges: list[dict] = []
    for e in raw_edges:
        a, b = e.get("from"), e.get("to")
        if a in id_map and b in id_map:
            edges.append(
                {
                    "id": str(uuid.uuid4()),
                    "source_id": id_map[a],
                    "target_id": id_map[b],
                    "kind": "flow",
                    "label": e.get("label") or None,
                }
            )

    # shift to positive coordinates
    if nodes:
        min_x = min(n["x"] for n in nodes)
        min_y = min(n["y"] for n in nodes)
        margin = 60
        for n in nodes:
            n["x"] += margin - min_x
            n["y"] += margin - min_y

    return nodes, edges, flow
