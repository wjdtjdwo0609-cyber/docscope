import uuid

NODE_W = 240
NODE_H = 90
X_GAP = 80
Y_GAP = 30


def tree_to_nodes_edges(tree: dict) -> tuple[list[dict], list[dict]]:
    """Convert a nested tree dict (title/summary/children) to flat nodes/edges
    with an initial layered layout. Sibling subtrees are stacked vertically
    without overlap."""
    nodes: list[dict] = []
    edges: list[dict] = []

    def walk(node: dict, depth: int, parent_id: str | None) -> tuple[str, int, int, float]:
        node_id = str(uuid.uuid4())
        self_idx = len(nodes)
        nodes.append(
            {
                "id": node_id,
                "parent_id": parent_id,
                "label": node.get("title", ""),
                "summary": node.get("summary", ""),
                "x": depth * (NODE_W + X_GAP),
                "y": 0.0,
            }
        )
        if parent_id is not None:
            edges.append(
                {
                    "id": str(uuid.uuid4()),
                    "source_id": parent_id,
                    "target_id": node_id,
                    "kind": "hierarchy",
                }
            )

        children = node.get("children") or []
        if not children:
            return node_id, self_idx, self_idx + 1, NODE_H

        child_info = [walk(c, depth + 1, node_id) for c in children]
        total_h = sum(h for _, _, _, h in child_info) + Y_GAP * (len(child_info) - 1)
        cursor = -total_h / 2
        for _, start, end, h in child_info:
            child_center_y = nodes[start]["y"]
            delta = (cursor + h / 2) - child_center_y
            for i in range(start, end):
                nodes[i]["y"] += delta
            cursor += h + Y_GAP

        return node_id, self_idx, len(nodes), max(NODE_H, total_h)

    walk(tree, 0, None)
    _shift_to_positive(nodes)
    return nodes, edges


def _shift_to_positive(nodes: list[dict], margin: float = 40.0) -> None:
    if not nodes:
        return
    min_y = min(n["y"] for n in nodes)
    min_x = min(n["x"] for n in nodes)
    dx = margin - min_x
    dy = margin - min_y
    for n in nodes:
        n["x"] += dx
        n["y"] += dy
