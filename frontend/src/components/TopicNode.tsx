import { Handle, Position, type NodeProps } from "reactflow";

export interface TopicNodeData {
  label: string;
  summary?: string;
  isRoot?: boolean;
  depth?: number;
  hasMemo?: boolean;
  selected?: boolean;
}

export function TopicNode({ data, selected }: NodeProps<TopicNodeData>) {
  const classes = ["topic-node"];
  if (selected) classes.push("selected");
  if (data.isRoot) classes.push("topic-node--root");
  const depth = Math.min(Math.max(data.depth ?? 0, 0), 3);
  classes.push(`topic-node--d${depth}`);
  return (
    <div className={classes.join(" ")}>
      <Handle type="target" position={Position.Left} />
      <div className="topic-node__title">
        {data.hasMemo && <span className="memo-badge" title="메모 있음">✦</span>}
        <span>{data.label}</span>
      </div>
      {data.summary && <div className="topic-node__summary">{data.summary}</div>}
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
