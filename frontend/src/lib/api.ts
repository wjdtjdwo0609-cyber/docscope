import type {
  BacklinksResponse,
  DiagramKind,
  DiagramPayload,
  DocumentPayload,
  NodeLabel,
  OllamaModel,
  Settings,
  WorkspaceInfo,
  WorkspaceOverviewPayload,
  WorkspaceTags,
} from "./types";

const BASE = "http://127.0.0.1:8765";

/** Error type carrying full HTTP context so the UI can show + copy details. */
export class ApiError extends Error {
  detail: {
    method: string;
    url: string;
    status?: number;
    statusText?: string;
    body?: string;
    parsed?: unknown;
    cause?: string;
  };
  constructor(message: string, detail: ApiError["detail"]) {
    super(message);
    this.name = "ApiError";
    this.detail = detail;
  }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const method = (init?.method ?? "GET").toUpperCase();
  const url = `${BASE}${path}`;
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    });
  } catch (e) {
    // Network / CORS / backend-down failure — fetch() rejects without a Response.
    const cause = e instanceof Error ? e.message : String(e);
    throw new ApiError(`네트워크 오류 (${method} ${path}): ${cause}`, {
      method,
      url,
      cause,
    });
  }
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    let parsed: unknown;
    let detailText = body;
    try {
      parsed = JSON.parse(body);
      const d = (parsed as { detail?: unknown })?.detail;
      if (typeof d === "string") detailText = d;
      else if (d !== undefined) detailText = JSON.stringify(d);
    } catch {
      /* not JSON — keep raw body */
    }
    const summary = detailText.length > 240 ? detailText.slice(0, 240) + "…" : detailText;
    throw new ApiError(
      `${res.status} ${res.statusText} (${method} ${path}): ${summary || "(empty body)"}`,
      {
        method,
        url,
        status: res.status,
        statusText: res.statusText,
        body,
        parsed,
      },
    );
  }
  return res.json();
}

export const api = {
  health: () => req<{ ok: boolean }>("/health"),
  listModels: () => req<{ models: OllamaModel[] }>("/models"),
  getSettings: () => req<Settings>("/settings"),
  updateSettings: (s: Partial<Settings>) =>
    req<Settings>("/settings", { method: "PUT", body: JSON.stringify(s) }),

  getWorkspace: () => req<WorkspaceInfo>("/workspace"),
  openWorkspace: (path: string) =>
    req<WorkspaceInfo>("/workspace/open", { method: "POST", body: JSON.stringify({ path }) }),
  refreshWorkspace: () => req<WorkspaceInfo>("/workspace/refresh", { method: "POST" }),
  closeWorkspace: () =>
    req<{ ok: boolean; recent: { path: string; last_opened_at: number }[] }>(
      "/workspace/close",
      { method: "POST" },
    ),
  getWorkspaceOverview: (folder?: string) =>
    req<WorkspaceOverviewPayload>(
      folder ? `/workspace/overview?folder=${encodeURIComponent(folder)}` : "/workspace/overview",
    ),
  getWorkspaceTags: () => req<WorkspaceTags>("/workspace/tags"),
  getBacklinks: (target: string) =>
    req<BacklinksResponse>(`/workspace/backlinks?target=${encodeURIComponent(target)}`),
  getNodeLabels: () => req<{ count: number; labels: NodeLabel[] }>("/workspace/node-labels"),

  openDocument: (rel_path: string) =>
    req<DocumentPayload>("/documents/open", {
      method: "POST",
      body: JSON.stringify({ rel_path }),
    }),
  convertDocument: (rel_path: string) =>
    req<DocumentPayload>("/documents/convert", {
      method: "POST",
      body: JSON.stringify({ rel_path }),
    }),
  deleteDocumentSidecar: (rel_path: string) =>
    req<{ ok: boolean }>("/documents/delete", {
      method: "POST",
      body: JSON.stringify({ rel_path }),
    }),

  moveNode: (
    rel_path: string,
    node_id: string,
    x: number,
    y: number,
    kind: DiagramKind = "tree",
  ) =>
    req<{ ok: boolean }>("/documents/nodes/move", {
      method: "POST",
      body: JSON.stringify({ rel_path, node_id, x, y, kind }),
    }),

  renameNode: (rel_path: string, node_id: string, new_label: string, kind: DiagramKind = "tree") =>
    req<{ ok: boolean; updated_refs: number; old_label: string; new_label: string }>(
      "/documents/nodes/rename",
      {
        method: "POST",
        body: JSON.stringify({ rel_path, node_id, new_label, kind }),
      },
    ),

  generateDiagram: (rel_path: string, kind: DiagramKind, regenerate = false) =>
    req<{ kind: DiagramKind; diagram: DiagramPayload; document: DocumentPayload }>(
      "/documents/diagrams/generate",
      { method: "POST", body: JSON.stringify({ rel_path, kind, regenerate }) },
    ),

  setActiveDiagram: (rel_path: string, kind: DiagramKind) =>
    req<DocumentPayload>("/documents/diagrams/active", {
      method: "POST",
      body: JSON.stringify({ rel_path, kind }),
    }),

  upsertNodeMemo: (rel_path: string, node_id: string, content: string) =>
    req<DocumentPayload>("/documents/memos/node/upsert", {
      method: "POST",
      body: JSON.stringify({ rel_path, node_id, content }),
    }),

  documentSource: (rel_path: string) =>
    req<{ type: string; content: string; render_as: "markdown" | "text" }>(
      "/documents/source",
      { method: "POST", body: JSON.stringify({ rel_path }) },
    ),

  importUrl: (url: string) =>
    req<{
      rel_path: string;
      title: string;
      saved_path: string;
      workspace: WorkspaceInfo;
    }>("/workspace/import-url", { method: "POST", body: JSON.stringify({ url }) }),

  createMoc: (body: { name: string; tag?: string; title?: string; extra_links?: string[] }) =>
    req<{ rel_path: string; name: string; workspace: WorkspaceInfo }>(
      "/workspace/moc/create",
      { method: "POST", body: JSON.stringify(body) },
    ),

  addHighlight: (body: {
    rel_path: string;
    text: string;
    prefix: string;
    suffix: string;
    color: string;
  }) =>
    req<{ highlight_id: string; document: DocumentPayload }>(
      "/documents/highlights/add",
      { method: "POST", body: JSON.stringify(body) },
    ),
  deleteHighlight: (rel_path: string, highlight_id: string) =>
    req<DocumentPayload>("/documents/highlights/delete", {
      method: "POST",
      body: JSON.stringify({ rel_path, highlight_id }),
    }),

  aiMemo: (body: { action: "clean" | "expand" | "summarize" | "prompt"; content: string; prompt?: string }) =>
    req<{ response: string; model: string; action: string }>("/ai/memo", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  aiSuggestTags: (body: { content: string; existing_tags?: string[]; workspace_tags?: string[] }) =>
    req<{ tags: string[]; model: string }>("/ai/suggest-tags", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  transcribeAudio: async (audio: Blob, filename: string, language?: string) => {
    const form = new FormData();
    form.append("audio", audio, filename);
    if (language) form.append("language", language);
    const url = `${BASE}/memo/transcribe`;
    let res: Response;
    try {
      res = await fetch(url, { method: "POST", body: form });
    } catch (e) {
      const cause = e instanceof Error ? e.message : String(e);
      throw new ApiError(`네트워크 오류 (POST /memo/transcribe): ${cause}`, {
        method: "POST",
        url,
        cause,
      });
    }
    if (!res.ok) {
      const body = await res.text().catch(() => "");
      let parsed: unknown;
      let detailText = body;
      try {
        parsed = JSON.parse(body);
        const d = (parsed as { detail?: unknown })?.detail;
        if (typeof d === "string") detailText = d;
        else if (d !== undefined) detailText = JSON.stringify(d);
      } catch {
        /* not JSON */
      }
      const summary = detailText.length > 240 ? detailText.slice(0, 240) + "…" : detailText;
      throw new ApiError(
        `${res.status} ${res.statusText} (POST /memo/transcribe): ${summary || "(empty body)"}`,
        {
          method: "POST",
          url,
          status: res.status,
          statusText: res.statusText,
          body,
          parsed,
        },
      );
    }
    return (await res.json()) as { text: string; language: string | null; model: string };
  },

  mlxStatus: () =>
    req<{ ok: boolean; text?: string[]; vision?: string[]; error?: string }>("/mlx/status"),
  mlxUnload: () => req<{ ok: boolean }>("/mlx/unload", { method: "POST" }),

  suggestLinks: (rel_path: string, node_id: string, limit = 6) =>
    req<{
      count: number;
      suggestions: {
        rel_path: string;
        doc_title: string;
        node_id: string;
        label: string;
        preview: string;
        score: number;
      }[];
    }>("/workspace/suggest-links", {
      method: "POST",
      body: JSON.stringify({ rel_path, node_id, limit }),
    }),
  searchSemantic: (query: string, limit = 8) =>
    req<{
      count: number;
      results: {
        rel_path: string;
        doc_title: string;
        node_id: string;
        label: string;
        preview: string;
        score: number;
      }[];
    }>("/workspace/search", {
      method: "POST",
      body: JSON.stringify({ query, limit }),
    }),
  reindexWorkspace: () =>
    req<{ ok: boolean; total: number; added: number; updated: number; reused: number; removed: number }>(
      "/workspace/reindex",
      { method: "POST" },
    ),

  verifyOcr: (rel_path: string, sample_size: number | null = 5) =>
    req<{
      docx_rel_path: string;
      md_rel_path: string;
      total_images: number;
      checked: number;
      results: {
        image_index: number;
        score?: number | null;
        coverage?: string | null;
        issues?: string[];
        missed_text?: string;
        extracted_preview?: string;
        error?: string;
      }[];
      summary: {
        mean_score: number | null;
        checked: number;
        total_images: number;
        flagged_images: number[];
        errors: number;
      };
    }>("/documents/verify-ocr", {
      method: "POST",
      body: JSON.stringify({ rel_path, sample_size }),
    }),

  bulkExportStatus: () =>
    req<{
      running: boolean;
      started_at: number;
      finished_at: number;
      files_total: number;
      files_done: number;
      current_file: string;
      current_image: number;
      current_image_total: number;
      exported: number;
      skipped_existing: number;
      skipped_empty: number;
      failed: { rel_path: string; error: string }[];
      exported_paths: string[];
      last_action: string;
    }>("/workspace/bulk-export-status"),

  bulkGenerateStatus: () =>
    req<{
      running: boolean;
      started_at: number;
      finished_at: number;
      files_total: number;
      files_done: number;
      current_file: string;
      current_kind: string;
      generated: number;
      skipped_existing: number;
      failed: { rel_path: string; error: string }[];
      last_action: string;
    }>("/workspace/bulk-generate-status"),

  bulkGenerateDiagrams: (body: { kinds?: ("mindmap" | "flow")[]; overwrite?: boolean; min_chars?: number } = {}) =>
    req<{
      files_total: number;
      generated: number;
      skipped_existing: number;
      failed: { rel_path: string; error: string }[];
    }>("/workspace/bulk-generate-diagrams", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  bulkExportMd: (body: { include_pdf?: boolean; overwrite?: boolean } = {}) =>
    req<{
      scanned: number;
      exported: number;
      skipped_existing: number;
      skipped_empty: number;
      failed: { rel_path: string; error: string }[];
      exported_paths: string[];
      workspace: WorkspaceInfo;
    }>("/workspace/bulk-export-md", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};
