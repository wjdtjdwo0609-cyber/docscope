import { Handle, Position, type NodeProps } from "reactflow";

export interface FlowNodeData {
  label: string;
  kind?: "start" | "step" | "decision" | "end" | string;
  selected?: boolean;
}

const GLYPH: Record<string, string> = {
  start: "▶",
  end: "■",
  decision: "◇",
  step: "",
};

const LABEL: Record<string, string> = {
  start: "시작",
  end: "끝",
  decision: "판단",
  step: "",
};

export function FlowNode({ data, selected }: NodeProps<FlowNodeData>) {
  const kind = (data.kind ?? "step") as keyof typeof GLYPH;
  const classes = ["flow-node", `flow-node--${kind}`];
  if (selected) classes.push("selected");
  const glyph = GLYPH[kind] ?? "";
  const caption = LABEL[kind] ?? "";
  return (
    <div className={classes.join(" ")}>
      <Handle type="target" position={Position.Top} />
      {caption && (
        <div className="flow-node__caption">
          {glyph && <span aria-hidden>{glyph}</span>}
          <span>{caption}</span>
        </div>
      )}
      <div className="flow-node__label">{data.label}</div>
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}
