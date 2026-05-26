export interface WorkspaceFile {
  rel_path: string;
  type: string;
  size: number;
  converted: boolean;
  is_moc?: boolean;
}

export interface WorkspaceInfo {
  path: string | null;
  name?: string;
  files?: WorkspaceFile[];
  recent?: { path: string; last_opened_at: number }[];
  error?: string;
}

export interface DiagramNode {
  id: string;
  parent_id: string | null;
  label: string;
  summary?: string;
  kind?: string;
  degree?: number;
  color?: string;     // explicit HSL/hex from backend (concept-map)
  is_hub?: boolean;   // concept-map: node bridges >1 documents
  x: number;
  y: number;
  doc_rel_path?: string;
  doc_title?: string;
}

export interface DiagramEdge {
  id: string;
  source_id: string;
  target_id: string;
  kind?: string;
  label?: string | null;
  doc_rel_path?: string;
}

export interface NodeMemo {
  content: string;
  updated_at: number;
  tags?: string[];
  wikilinks?: string[];
}

export interface NodeLabel {
  label: string;
  rel_paths: string[];
}

export interface BacklinkRef {
  rel_path: string;
  doc_title: string;
  node_id: string;
  node_label: string;
  memo_excerpt: string;
}

export interface BacklinksResponse {
  target: string;
  count: number;
  references: BacklinkRef[];
}

export interface TagOccurrence {
  rel_path: string;
  node_id: string;
  node_label: string;
  tag: string;
}

export interface TagSummary {
  tag: string;
  display: string;
  count: number;
  occurrences: TagOccurrence[];
}

export interface WorkspaceTags {
  workspace: string;
  tags: TagSummary[];
}

export interface Highlight {
  id: string;
  text: string;
  prefix: string;
  suffix: string;
  color: "yellow" | "green" | "pink" | "blue" | string;
  created_at: number;
}

export type DiagramKind = "tree" | "mindmap" | "flow";

export interface DiagramPayload {
  nodes: DiagramNode[];
  edges: DiagramEdge[];
  generated_at?: number;
  model?: string;
}

export interface DocumentPayload {
  version: number;
  source: string;
  source_name: string;
  type: string;
  title: string;
  ingested_at: number;
  updated_at: number;
  models: { structure: string; ocr: string };
  diagrams: Partial<Record<DiagramKind, DiagramPayload>>;
  active_diagram: DiagramKind;
  node_memos: Record<string, NodeMemo>;
  highlights?: Highlight[];
  exported_md?: string;
}

export interface WorkspaceOverviewPayload {
  workspace: string;
  documents: {
    rel_path: string;
    title: string;
    origin_x: number;
    origin_y: number;
    width: number;
    height: number;
  }[];
  nodes: DiagramNode[];
  edges: DiagramEdge[];
}

export interface OllamaModel {
  name: string;
  size: number | null;
}

export type LlmBackend = "ollama" | "mlx";

export interface Settings {
  structure_backend: LlmBackend;
  structure_model: string;
  structure_model_mlx: string;
  ocr_backend: LlmBackend;
  ocr_model: string;
  ocr_model_mlx: string;
  current_workspace: string | null;
}
