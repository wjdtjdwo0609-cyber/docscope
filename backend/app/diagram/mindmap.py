"""Hybrid mindmap layout.

- Depth 0 (root): center
- Depth 1, 2: radial (concentric rings), angular wedges weighted by leaf count
- Depth 3+: each depth-2 node spawns a bracket/tree extending outward from
  its radial position. Subsequent depths move further outward; siblings
  stack tangentially to the radial direction.

This keeps the classic "mind map blossom" feel for the inner two rings
while preventing hairball / ring-crowding once the tree gets deep.
"""

import math
from typing import Optional


RADIUS_STEP = 260        # distance between depth 0→1 and 1→2 rings
BRACKET_H_STEP = 200     # outward step per bracket depth (depth 3, 4, …)
BRACKET_V_STEP = 110     # tangential spacing per leaf in the bracket part
LEAF_ANGLE_BUFFER = 0.05 # tiny gap between adjacent sibling wedges (radians)


def mindmap_from_tree(tree_nodes: list[dict], tree_edges: list[dict]) -> tuple[list[dict], list[dict]]:
    """Return (new_nodes, edges_copy) with x/y recomputed as a hybrid layout.

    IDs / labels / summaries / parent_id preserved — only x/y change, so
    memos keyed by node_id keep working when switching between diagram views.
    """
    by_id = {n["id"]: dict(n) for n in tree_nodes}
    children: dict[Optional[str], list[str]] = {}
    for n in tree_nodes:
        children.setdefault(n["parent_id"], []).append(n["id"])

    roots = children.get(None, [])
    if not roots:
        return [], list(tree_edges)

    # leaf count: used for weighting angular wedges AND tangential spacing in brackets
    leaves: dict[str, int] = {}

    def count_leaves(node_id: str) -> int:
        if node_id in leaves:
            return leaves[node_id]
        kids = children.get(node_id, [])
        leaves[node_id] = 1 if not kids else sum(count_leaves(k) for k in kids)
        return leaves[node_id]

    for r in roots:
        count_leaves(r)

    positions: dict[str, tuple[float, float]] = {}

    def place_bracket(node_id: str, anchor_id: str, direction_angle: float,
                      sub_depth: int, local_y: float) -> None:
        """Place a node inside a bracket subtree anchored at a depth-2 node.

        Local frame: +x = radial-outward from root, +y = CCW-tangent. All nodes
        in one subtree share the same anchor (the depth-2 root), so local_y is
        absolute within that subtree.
        """
        ax, ay = positions[anchor_id]
        ox, oy = math.cos(direction_angle), math.sin(direction_angle)
        tx, ty = -math.sin(direction_angle), math.cos(direction_angle)
        local_x = sub_depth * BRACKET_H_STEP
        vy = local_y * BRACKET_V_STEP
        positions[node_id] = (ax + local_x * ox + vy * tx, ay + local_x * oy + vy * ty)

        kids = children.get(node_id, [])
        if not kids:
            return
        total_span = sum(leaves[k] for k in kids)
        cursor = local_y - total_span / 2
        for k in kids:
            span = leaves[k]
            kid_ly = cursor + span / 2
            place_bracket(k, anchor_id, direction_angle, sub_depth + 1, kid_ly)
            cursor += span

    def place_radial(node_id: str, depth: int, angle_start: float, angle_end: float) -> None:
        center = (angle_start + angle_end) / 2
        if depth == 0:
            positions[node_id] = (0.0, 0.0)
        else:
            r = depth * RADIUS_STEP
            positions[node_id] = (r * math.cos(center), r * math.sin(center))

        kids = children.get(node_id, [])
        if not kids:
            return

        if depth >= 2:
            # depth-2 node: hand off to bracket layout (outward from `center` angle)
            total_span = sum(leaves[k] for k in kids)
            cursor = -total_span / 2
            for k in kids:
                span = leaves[k]
                kid_ly = cursor + span / 2
                place_bracket(k, node_id, center, sub_depth=1, local_y=kid_ly)
                cursor += span
        else:
            # radial recursion for depth 0→1 and 1→2
            total = sum(leaves[k] for k in kids) or 1
            span = angle_end - angle_start
            gap = LEAF_ANGLE_BUFFER if len(kids) > 1 else 0.0
            total_gap = gap * max(0, len(kids) - 1)
            available = max(0.0, span - total_gap)
            cursor = angle_start
            for i, k in enumerate(kids):
                share = available * (leaves[k] / total)
                place_radial(k, depth + 1, cursor, cursor + share)
                cursor += share + (gap if i < len(kids) - 1 else 0.0)

    if len(roots) == 1:
        place_radial(roots[0], 0, 0.0, 2 * math.pi)
    else:
        total = sum(leaves[r] for r in roots) or 1
        cursor = 0.0
        for r in roots:
            share = 2 * math.pi * (leaves[r] / total)
            place_radial(r, 0, cursor, cursor + share)
            cursor += share

    new_nodes = []
    for n in tree_nodes:
        nid = n["id"]
        x, y = positions.get(nid, (0.0, 0.0))
        new_nodes.append({**by_id[nid], "x": x, "y": y})

    if new_nodes:
        min_x = min(n["x"] for n in new_nodes)
        min_y = min(n["y"] for n in new_nodes)
        margin = 80
        for n in new_nodes:
            n["x"] += margin - min_x
            n["y"] += margin - min_y

    return new_nodes, [dict(e) for e in tree_edges]
