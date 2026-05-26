import { useCallback, useMemo, useRef } from "react";
import ReactFlow, {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  type Edge,
  type Node,
  type NodeChange,
  type OnNodesChange,
  applyNodeChanges,
} from "reactflow";
import "reactflow/dist/style.css";

import type { DiagramEdge, DiagramKind, DiagramNode, NodeMemo } from "../lib/types";
import { FlowNode } from "./FlowNode";
import { TopicNode } from "./TopicNode";

const nodeTypes = {
  topic: TopicNode,
  flow: FlowNode,
};

export interface CanvasProps {
  nodes: DiagramNode[];
  edges: DiagramEdge[];
  nodeMemos: Record<string, NodeMemo>;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  onNodeMoved: (nodeId: string, x: number, y: number) => void;
  onOverviewNodeClick?: (docRelPath: string) => void;
  diagramKind?: DiagramKind;
  readOnly?: boolean;
}

export function Canvas({
  nodes,
  edges,
  nodeMemos,
  selectedId,
  onSelect,
  onNodeMoved,
  onOverviewNodeClick,
  diagramKind = "tree",
  readOnly,
}: CanvasProps) {
  const depthById = useMemo(() => {
    const byId = new Map(nodes.map((n) => [n.id, n]));
    const cache = new Map<string, number>();
    const depthOf = (id: string): number => {
      const cached = cache.get(id);
      if (cached !== undefined) return cached;
      const node = byId.get(id);
      if (!node || node.parent_id === null || !byId.has(node.parent_id)) {
        cache.set(id, 0);
        return 0;
      }
      const d = depthOf(node.parent_id) + 1;
      cache.set(id, d);
      return d;
    };
    for (const n of nodes) depthOf(n.id);
    return cache;
  }, [nodes]);

  const rfNodes = useMemo<Node[]>(() => {
    if (diagramKind === "flow") {
      return nodes.map((n) => ({
        id: n.id,
        type: "flow",
        position: { x: n.x, y: n.y },
        draggable: !readOnly,
        data: { label: n.label, kind: n.kind ?? "step" },
        selected: n.id === selectedId,
      }));
    }
    // tree & mindmap
    return nodes.map((n) => ({
      id: n.id,
      type: "topic",
      position: { x: n.x, y: n.y },
      draggable: !readOnly,
      data: {
        label: n.label,
        summary: n.summary,
        isRoot: n.parent_id === null,
        depth: depthById.get(n.id) ?? 0,
        hasMemo: !!nodeMemos[n.id]?.content?.trim(),
      },
      selected: n.id === selectedId,
    }));
  }, [nodes, nodeMemos, selectedId, depthById, diagramKind, readOnly]);

  const rfEdges = useMemo<Edge[]>(
    () =>
      edges.map((e) => {
        const isFlow = diagramKind === "flow";
        const touchingSelected =
          !!selectedId && (e.source_id === selectedId || e.target_id === selectedId);
        const edgeLabel = (e as DiagramEdge).label ?? undefined;
        const type = isFlow ? "step" : "smoothstep";
        const className = isFlow
          ? touchingSelected
            ? "flow-edge flow-edge--active"
            : "flow-edge"
          : undefined;
        const arrowColor = isFlow
          ? touchingSelected
            ? "#0a84ff"
            : "#6e6e73"
          : "#64748b";

        return {
          id: e.id,
          source: e.source_id,
          target: e.target_id,
          type,
          label: edgeLabel,
          labelBgPadding: [6, 3] as [number, number],
          labelBgBorderRadius: 999,
          labelBgStyle: isFlow
            ? { fill: "var(--panel)", stroke: "var(--border)" }
            : undefined,
          labelStyle: isFlow
            ? { fontSize: 11, fontWeight: 600, fill: "var(--text)" }
            : { fontSize: 10, fill: "var(--muted)" },
          className,
          markerEnd: {
            type: MarkerType.ArrowClosed,
            width: isFlow ? 14 : 16,
            height: isFlow ? 14 : 16,
            color: arrowColor,
          },
        };
      }),
    [edges, diagramKind, selectedId],
  );

  const stateRef = useRef(rfNodes);
  stateRef.current = rfNodes;

  const onNodesChange: OnNodesChange = useCallback(
    (changes: NodeChange[]) => {
      const next = applyNodeChanges(changes, stateRef.current);
      stateRef.current = next;
      for (const c of changes) {
        if (c.type === "position" && !c.dragging && c.position) {
          onNodeMoved(c.id, c.position.x, c.position.y);
        }
      }
    },
    [onNodeMoved],
  );

  const virtualize = rfNodes.length > 200;

  return (
    <ReactFlow
      key={diagramKind}
      nodes={rfNodes}
      edges={rfEdges}
      nodeTypes={nodeTypes}
      onlyRenderVisibleElements={virtualize}
      onNodesChange={onNodesChange}
      onNodeClick={(_, n) => {
        const topic = nodes.find((tn) => tn.id === n.id);
        if (onOverviewNodeClick && topic?.doc_rel_path) {
          onOverviewNodeClick(topic.doc_rel_path);
        } else {
          onSelect(n.id);
        }
      }}
      onPaneClick={() => onSelect(null)}
      fitView
      fitViewOptions={{ padding: 0.2 }}
      minZoom={0.05}
      maxZoom={2}
    >
      <Background gap={22} size={1.6} color="var(--canvas-dot)" />
      <Controls />
      <MiniMap pannable zoomable maskColor="rgba(15, 23, 42, 0.08)" />
    </ReactFlow>
  );
}
