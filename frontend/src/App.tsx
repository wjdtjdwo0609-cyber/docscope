import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Canvas } from "./components/Canvas";
import { CommandPalette } from "./components/CommandPalette";
import { BulkDiagramProgress } from "./components/BulkDiagramProgress";
import { BulkExportProgress } from "./components/BulkExportProgress";
import { ErrorLogPanel } from "./components/ErrorLogPanel";
import { InlineError } from "./components/InlineError";
import { MemoPanel } from "./components/MemoPanel";
import { MocViewer } from "./components/MocViewer";
import { OcrVerifyModal } from "./components/OcrVerifyModal";
import { SettingsDialog } from "./components/SettingsDialog";
import { Sidebar } from "./components/Sidebar";
import { SourceViewer } from "./components/SourceViewer";
import { api } from "./lib/api";
import {
  installGlobalErrorHandlers,
  logError,
  subscribe as subscribeErrors,
  type ErrorEntry,
} from "./lib/errorLog";
import type {
  DiagramKind,
  DocumentPayload,
  NodeLabel,
  TagSummary,
  WorkspaceInfo,
  WorkspaceOverviewPayload,
} from "./lib/types";
import "./App.css";

const KIND_LABELS: Record<DiagramKind, string> = {
  tree: "트리",
  mindmap: "마인드맵",
  flow: "플로우차트",
};

const PER_DOC_KINDS: DiagramKind[] = ["tree", "mindmap", "flow"];

function App() {
  const [backendReady, setBackendReady] = useState(false);
  const [workspace, setWorkspace] = useState<WorkspaceInfo | null>(null);
  const [activeDocPath, setActiveDocPath] = useState<string | null>(null);
  const [doc, setDoc] = useState<DocumentPayload | null>(null);
  const [overview, setOverview] = useState<WorkspaceOverviewPayload | null>(null);
  const [tags, setTags] = useState<TagSummary[]>([]);
  const [nodeLabels, setNodeLabels] = useState<NodeLabel[]>([]);
  const [overviewFolder, setOverviewFolder] = useState<string | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [generatingKind, setGeneratingKind] = useState<DiagramKind | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [errorEntry, setErrorEntry] = useState<ErrorEntry | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [errorLogOpen, setErrorLogOpen] = useState(false);
  const [errorCount, setErrorCount] = useState(0);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [ocrVerifyOpen, setOcrVerifyOpen] = useState(false);
  const [ocrVerifyBusy, setOcrVerifyBusy] = useState(false);
  const [ocrVerifyError, setOcrVerifyError] = useState<string | null>(null);
  const [ocrVerifyResult, setOcrVerifyResult] = useState<Awaited<ReturnType<typeof api.verifyOcr>> | null>(null);
  const [bulkProgressOpen, setBulkProgressOpen] = useState(false);
  const [bulkStatus, setBulkStatus] = useState<Awaited<ReturnType<typeof api.bulkExportStatus>> | null>(null);
  const [bulkFinalError, setBulkFinalError] = useState<string | null>(null);
  const [diagProgressOpen, setDiagProgressOpen] = useState(false);
  const [diagStatus, setDiagStatus] = useState<Awaited<ReturnType<typeof api.bulkGenerateStatus>> | null>(null);
  const [diagFinalError, setDiagFinalError] = useState<string | null>(null);
  const [rightTab, setRightTab] = useState<"memo" | "source">("memo");

  // undo/redo for node drag (position only — safe to revert with no side-effects)
  type MoveEntry = {
    kind: DiagramKind;
    nodeId: string;
    fromX: number;
    fromY: number;
    toX: number;
    toY: number;
  };
  const moveHistoryRef = useRef<MoveEntry[]>([]);
  const moveFutureRef = useRef<MoveEntry[]>([]);
  const HISTORY_LIMIT = 50;

  useEffect(() => {
    installGlobalErrorHandlers();
    return subscribeErrors((e) => setErrorCount(e.length));
  }, []);

  // Funnel inline errors through the global log so the user can review/copy
  // every one — not just the last setError() value.
  const reportError = useCallback((e: unknown, source: string) => {
    const entry = logError(e, source);
    setError(entry.message);
    setErrorEntry(entry);
    return entry;
  }, []);

  const dismissError = useCallback(() => {
    setError(null);
    setErrorEntry(null);
  }, []);

  // Global ⌘P / Ctrl+P to toggle the command palette.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key.toLowerCase() === "p") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    let stop = false;
    const poll = async () => {
      for (let i = 0; i < 60 && !stop; i++) {
        try {
          await api.health();
          if (!stop) setBackendReady(true);
          return;
        } catch {
          await new Promise((r) => setTimeout(r, 500));
        }
      }
      if (!stop) reportError("백엔드에 연결할 수 없습니다 (포트 8765).", "backend.health");
    };
    poll();
    return () => {
      stop = true;
    };
  }, []);

  useEffect(() => {
    if (!backendReady) return;
    api.getWorkspace().then(setWorkspace).catch((e) => reportError(e, "getWorkspace"));
  }, [backendReady]);

  // detect any bulk job already running (e.g. started in a prior session or
  // via the API directly) and auto-open the matching progress modal.
  useEffect(() => {
    if (!backendReady) return;
    let cancelled = false;
    (async () => {
      try {
        const exp = await api.bulkExportStatus();
        if (!cancelled && exp.running) {
          setBulkStatus(exp);
          setBulkProgressOpen(true);
        }
      } catch { /* ignore */ }
      try {
        const diag = await api.bulkGenerateStatus();
        if (!cancelled && diag.running) {
          setDiagStatus(diag);
          setDiagProgressOpen(true);
        }
      } catch { /* ignore */ }
    })();
    return () => { cancelled = true; };
  }, [backendReady]);

  // pull tags whenever the workspace path changes or a save happens that
  // might have touched memos.
  const refreshTags = useCallback(async () => {
    if (!backendReady) return;
    try {
      const r = await api.getWorkspaceTags();
      setTags(r.tags);
    } catch {
      /* ignore */
    }
  }, [backendReady]);

  useEffect(() => {
    if (!workspace?.path) return;
    refreshTags();
  }, [workspace?.path, refreshTags]);

  const refreshNodeLabels = useCallback(async () => {
    if (!backendReady) return;
    try {
      const r = await api.getNodeLabels();
      setNodeLabels(r.labels);
    } catch {
      /* ignore */
    }
  }, [backendReady]);

  useEffect(() => {
    if (!workspace?.path) return;
    refreshNodeLabels();
  }, [workspace?.path, refreshNodeLabels]);

  const refreshWorkspace = useCallback(async () => {
    try {
      setWorkspace(await api.refreshWorkspace());
    } catch (e: any) {
      reportError(e, "refreshWorkspace");
    }
  }, [reportError]);

  const openDoc = useCallback(
    async (rel_path: string) => {
      setActiveDocPath(rel_path);
      setOverview(null);
      setSelectedNodeId(null);
      dismissError();
      const file = workspace?.files?.find((f) => f.rel_path === rel_path);
      // MOC files are hand-curated — skip LLM conversion, render as MOC viewer
      if (file?.is_moc) {
        setDoc(null);
        return;
      }
      setAnalyzing(true);
      try {
        const data = file?.converted
          ? await api.openDocument(rel_path)
          : await api.convertDocument(rel_path);
        setDoc(data);
        if (!file?.converted) await refreshWorkspace();
      } catch (e: any) {
        reportError(e, file?.converted ? "openDocument" : "convertDocument");
        setDoc(null);
      } finally {
        setAnalyzing(false);
      }
    },
    [workspace, refreshWorkspace, reportError, dismissError],
  );

  const openOverview = useCallback(async (folder?: string) => {
    setActiveDocPath(null);
    setDoc(null);
    setSelectedNodeId(null);
    dismissError();
    setAnalyzing(true);
    setOverviewFolder(folder ?? null);
    try {
      setOverview(await api.getWorkspaceOverview(folder));
    } catch (e: any) {
      reportError(e, "getWorkspaceOverview");
    } finally {
      setAnalyzing(false);
    }
  }, [reportError, dismissError]);

  const openInObsidian = useCallback(async () => {
    if (!workspace?.path) return;
    dismissError();
    try {
      // `obsidian://open?path=…` only works for already-registered vaults.
      // Use the macOS `open -a Obsidian <folder>` flow instead so Obsidian
      // prompts the user to trust + register the workspace as a vault the
      // first time, then just reopens it on subsequent clicks.
      const { openPath } = await import("@tauri-apps/plugin-opener");
      await openPath(workspace.path, "Obsidian");
    } catch (e: any) {
      reportError(e, "openInObsidian");
    }
  }, [workspace?.path, reportError, dismissError]);

  const verifyOcrRun = useCallback(
    async (full: boolean) => {
      if (!activeDocPath) return;
      setOcrVerifyOpen(true);
      setOcrVerifyBusy(true);
      setOcrVerifyError(null);
      try {
        const r = await api.verifyOcr(activeDocPath, full ? null : 5);
        setOcrVerifyResult(r);
      } catch (e: any) {
        const msg = e?.message ?? String(e);
        setOcrVerifyError(msg);
        setOcrVerifyResult(null);
      } finally {
        setOcrVerifyBusy(false);
      }
    },
    [activeDocPath],
  );

  const verifyOcrOpen = useCallback(() => {
    if (!activeDocPath) return;
    // reset prior state when opening fresh
    setOcrVerifyResult(null);
    setOcrVerifyError(null);
    verifyOcrRun(false);
  }, [activeDocPath, verifyOcrRun]);

  const bulkExportMd = useCallback(async () => {
    if (!workspace?.path) return;
    const convertible = (workspace.files ?? []).filter((f) =>
      ["hwp", "hwpx", "pptx", "rtf", "odt", "docx"].includes(f.type.toLowerCase()),
    );
    if (convertible.length === 0) {
      reportError("변환 대상 파일이 없어요 (HWP/HWPX/PPTX/RTF/ODT/DOCX).", "bulkExportMd.precheck");
      return;
    }
    setBulkFinalError(null);
    setBulkProgressOpen(true);
    // first poll so the modal shows initial state immediately
    api.bulkExportStatus().then(setBulkStatus).catch(() => {});

    try {
      const r = await api.bulkExportMd({ include_pdf: false });
      setWorkspace(r.workspace);
      // final poll to lock in counts
      try { setBulkStatus(await api.bulkExportStatus()); } catch {}
      // Bulk completion is informational, not an error — keep it as a plain
      // status string so it isn't logged into the error panel.
      setError(
        `변환 완료 — 스캔 ${r.scanned} · 신규 ${r.exported} · 건너뜀 ${r.skipped_existing}` +
        (r.failed.length > 0 ? ` · 실패 ${r.failed.length}` : ""),
      );
      setErrorEntry(null);
    } catch (e: any) {
      const entry = reportError(e, "bulkExportMd");
      setBulkFinalError(entry.message);
    }
  }, [workspace?.path, workspace?.files, reportError]);

  // poll bulk-export status while modal is open AND backend is running OR
  // we don't yet know whether it's running. Stops once backend reports stopped.
  useEffect(() => {
    if (!bulkProgressOpen) return;
    let cancelled = false;
    const tick = async () => {
      try {
        const s = await api.bulkExportStatus();
        if (cancelled) return;
        setBulkStatus(s);
        if (s.running) setTimeout(tick, 1500);
      } catch {
        if (!cancelled) setTimeout(tick, 3000);
      }
    };
    tick();
    return () => {
      cancelled = true;
    };
  }, [bulkProgressOpen]);

  const bulkGenerateDiagrams = useCallback(async () => {
    if (!workspace?.path) return;
    setDiagFinalError(null);
    setDiagProgressOpen(true);
    api.bulkGenerateStatus().then(setDiagStatus).catch(() => {});
    try {
      await api.bulkGenerateDiagrams({ kinds: ["mindmap", "flow"] });
      try { setDiagStatus(await api.bulkGenerateStatus()); } catch {}
    } catch (e: any) {
      setDiagFinalError(e?.message ?? String(e));
    }
  }, [workspace?.path]);

  // poll diagram generate status while open
  useEffect(() => {
    if (!diagProgressOpen) return;
    let cancelled = false;
    const tick = async () => {
      try {
        const s = await api.bulkGenerateStatus();
        if (cancelled) return;
        setDiagStatus(s);
        if (s.running) setTimeout(tick, 1500);
      } catch {
        if (!cancelled) setTimeout(tick, 3000);
      }
    };
    tick();
    return () => {
      cancelled = true;
    };
  }, [diagProgressOpen]);

  const openTag = useCallback(
    async (tag: string) => {
      const entry = tags.find((t) => t.tag === tag || t.display === tag);
      if (!entry || entry.occurrences.length === 0) return;
      const first = entry.occurrences[0];
      await openDoc(first.rel_path);
      setSelectedNodeId(first.node_id);
    },
    [tags, openDoc],
  );

  const promoteTag = useCallback(
    async (tag: TagSummary) => {
      try {
        const r = await api.createMoc({
          name: tag.display,
          tag: tag.tag,
          title: `${tag.display} MOC`,
        });
        setWorkspace(r.workspace);
        openDoc(r.rel_path);
      } catch (e: any) {
        reportError(e, "promoteTag");
      }
    },
    [openDoc, reportError],
  );

const activeKind: DiagramKind = doc?.active_diagram ?? "tree";
  const activeDiagram = doc?.diagrams?.[activeKind];
  const displayNodes = useMemo(() => activeDiagram?.nodes ?? [], [activeDiagram]);
  const displayEdges = useMemo(() => activeDiagram?.edges ?? [], [activeDiagram]);

  const applyMove = useCallback(
    (kind: DiagramKind, nodeId: string, x: number, y: number) => {
      if (!doc || !activeDocPath) return;
      const current = doc.diagrams[kind];
      if (!current) return;
      const nextNodes = current.nodes.map((n) => (n.id === nodeId ? { ...n, x, y } : n));
      setDoc({
        ...doc,
        diagrams: { ...doc.diagrams, [kind]: { ...current, nodes: nextNodes } },
      });
      api.moveNode(activeDocPath, nodeId, x, y, kind).catch((e) => console.error("moveNode", e));
    },
    [doc, activeDocPath],
  );

  const onNodeMoved = useCallback(
    (nodeId: string, x: number, y: number) => {
      if (!doc || !activeDocPath) return;
      const kind = doc.active_diagram;
      const current = doc.diagrams[kind];
      if (!current) return;
      const prev = current.nodes.find((n) => n.id === nodeId);
      if (!prev) return;
      if (prev.x === x && prev.y === y) return;
      const entry: MoveEntry = {
        kind,
        nodeId,
        fromX: prev.x,
        fromY: prev.y,
        toX: x,
        toY: y,
      };
      moveHistoryRef.current.push(entry);
      if (moveHistoryRef.current.length > HISTORY_LIMIT) moveHistoryRef.current.shift();
      moveFutureRef.current = [];
      applyMove(kind, nodeId, x, y);
    },
    [doc, activeDocPath, applyMove],
  );

  const undoMove = useCallback(() => {
    const h = moveHistoryRef.current;
    if (h.length === 0) return;
    const last = h.pop()!;
    moveFutureRef.current.push(last);
    applyMove(last.kind, last.nodeId, last.fromX, last.fromY);
  }, [applyMove]);

  const redoMove = useCallback(() => {
    const f = moveFutureRef.current;
    if (f.length === 0) return;
    const last = f.pop()!;
    moveHistoryRef.current.push(last);
    if (moveHistoryRef.current.length > HISTORY_LIMIT) moveHistoryRef.current.shift();
    applyMove(last.kind, last.nodeId, last.toX, last.toY);
  }, [applyMove]);

  // clear history when switching doc
  useEffect(() => {
    moveHistoryRef.current = [];
    moveFutureRef.current = [];
  }, [activeDocPath]);

  // Cmd/Ctrl+Z undo · Cmd/Ctrl+Shift+Z redo (skip while typing)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      if (!mod) return;
      if (e.key.toLowerCase() !== "z") return;
      const t = e.target as HTMLElement | null;
      if (t) {
        const tag = t.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA" || t.isContentEditable) return;
      }
      e.preventDefault();
      if (e.shiftKey) redoMove();
      else undoMove();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [undoMove, redoMove]);

  // bubble memo updates: refresh tags + node labels after a save so the
  // sidebar/autocomplete reflect newly added tags or wikilink targets.
  const setDocAndRefresh = useCallback(
    (d: DocumentPayload | ((prev: DocumentPayload | null) => DocumentPayload) | null) => {
      setDoc((prev) => {
        const next = typeof d === "function" ? (d as any)(prev) : d;
        return next;
      });
      refreshTags();
      refreshNodeLabels();
    },
    [refreshTags, refreshNodeLabels],
  );

  const jumpToRef = useCallback(
    async (relPath: string, targetNodeId?: string) => {
      await openDoc(relPath);
      if (targetNodeId) setSelectedNodeId(targetNodeId);
    },
    [openDoc],
  );

  const regenerateActive = useCallback(async () => {
    if (!doc || !activeDocPath) return;
    const kind = doc.active_diagram;
    if (kind === "tree") return; // tree is produced during conversion, not via /generate
    setGeneratingKind(kind);
    dismissError();
    try {
      await api.generateDiagram(activeDocPath, kind, true);
      const updated = await api.setActiveDiagram(activeDocPath, kind);
      setDoc(updated);
      setSelectedNodeId(null);
    } catch (e: any) {
      reportError(e, `regenerate.${kind}`);
    } finally {
      setGeneratingKind(null);
    }
  }, [doc, activeDocPath, reportError, dismissError]);

  // 트리 + 마인드맵 + 플로우 한번에 재생성 — 본문이 바뀌었을 때 사용.
  // 메모/하이라이트는 백엔드에서 보존함.
  const regenerateAll = useCallback(async () => {
    if (!doc || !activeDocPath) return;
    setGeneratingKind("tree"); // 표시용
    dismissError();
    try {
      // 1. convert: 본문 재추출 + 트리 새로 생성 (메모/하이라이트 보존)
      await api.convertDocument(activeDocPath);
      // 2. mindmap: 새 트리에서 레이아웃 (LLM 호출 없음, 빠름)
      setGeneratingKind("mindmap");
      await api.generateDiagram(activeDocPath, "mindmap", true);
      // 3. flow: LLM 호출 (~30초). 실패해도 트리/마인드맵은 보존됨.
      setGeneratingKind("flow");
      try {
        await api.generateDiagram(activeDocPath, "flow", true);
      } catch (e: any) {
        // flow LLM 실패해도 다른 다이어그램은 살아있음 — 경고만 표시
        reportError(
          `플로우 재생성 실패 (트리·마인드맵은 갱신됨): ${e?.message ?? e}`,
          "regenerateAll.flow",
        );
      }
      const updated = await api.setActiveDiagram(activeDocPath, doc.active_diagram);
      setDoc(updated);
      setSelectedNodeId(null);
    } catch (e: any) {
      reportError(e, "regenerateAll");
    } finally {
      setGeneratingKind(null);
    }
  }, [doc, activeDocPath, reportError, dismissError]);

  const switchKind = useCallback(
    async (kind: DiagramKind) => {
      if (!doc || !activeDocPath) return;
      if (doc.active_diagram === kind) return;

      dismissError();

      const already = doc.diagrams[kind];
      if (already) {
        setDoc({ ...doc, active_diagram: kind });
        setSelectedNodeId(null);
        try {
          const updated = await api.setActiveDiagram(activeDocPath, kind);
          setDoc(updated);
        } catch (e: any) {
          reportError(e, `setActiveDiagram.${kind}`);
        }
        return;
      }

      setGeneratingKind(kind);
      try {
        const r = await api.generateDiagram(activeDocPath, kind);
        const updated = await api.setActiveDiagram(activeDocPath, kind);
        setDoc(updated);
        setSelectedNodeId(null);
        void r;
      } catch (e: any) {
        reportError(e, `generateDiagram.${kind}`);
      } finally {
        setGeneratingKind(null);
      }
    },
    [doc, activeDocPath, reportError, dismissError],
  );

  if (!backendReady) {
    return (
      <div className="boot-screen">
        <h1>DocScope</h1>
        <p>백엔드 기동 중…</p>
        {error && (
          <InlineError
            message={error}
            entry={errorEntry}
            onDismiss={dismissError}
            onOpenLog={() => setErrorLogOpen(true)}
          />
        )}
      </div>
    );
  }

  const inOverview = overview !== null && doc === null;
  const activeFile = activeDocPath
    ? workspace?.files?.find((f) => f.rel_path === activeDocPath)
    : null;
  const inMoc = !!activeFile?.is_moc && !inOverview;
  const selectedNode = displayNodes.find((n) => n.id === selectedNodeId) ?? null;
  const memosAvailable = activeKind === "tree" || activeKind === "mindmap";
  const selectedMemo = memosAvailable && selectedNodeId && doc
    ? doc.node_memos?.[selectedNodeId] ?? null
    : null;

  return (
    <div className="app">
      <Sidebar
        workspace={workspace}
        onWorkspaceChanged={(ws) => {
          setWorkspace(ws);
          setDoc(null);
          setOverview(null);
          setActiveDocPath(null);
        }}
        activeDocPath={activeDocPath}
        overviewMode={inOverview}
        tags={tags}
        onOpenDoc={openDoc}
        onOpenOverview={openOverview}
        onOpenInObsidian={openInObsidian}
        onOpenTag={openTag}
        onPromoteTag={promoteTag}
        onOpenSettings={() => setSettingsOpen(true)}
        onOpenErrorLog={() => setErrorLogOpen(true)}
        onBulkExportMd={bulkExportMd}
        onBulkGenerateDiagrams={bulkGenerateDiagrams}
        errorCount={errorCount}
        onImportedUrl={(relPath, ws) => {
          setWorkspace(ws);
          openDoc(relPath);
        }}
      />

      <main className="canvas-area">
        {error && (
          <InlineError
            message={error}
            entry={errorEntry}
            onDismiss={dismissError}
            onOpenLog={() => setErrorLogOpen(true)}
          />
        )}
        {(analyzing || generatingKind) && (
          <div className="status-overlay">
            {generatingKind ? `${KIND_LABELS[generatingKind]} 생성 중…` : "분석 중…"}
          </div>
        )}

        {!workspace?.path ? (
          <div className="placeholder">
            <h2>워크스페이스 폴더를 열어 시작하세요</h2>
            <p>좌측 "폴더 열기"에서 PDF / Markdown 이 들어 있는 폴더를 고르세요.</p>
          </div>
        ) : inOverview && overview ? (
          <>
            <div className="canvas-toolbar">
              <span className="canvas-toolbar__title">
                📊 {overviewFolder ? `${overviewFolder} 폴더 보기` : "워크스페이스 전체 보기"}
              </span>
              <span className="canvas-toolbar__hint">노드 클릭 → 해당 문서로 이동</span>
            </div>
            <Canvas
              nodes={overview.nodes}
              edges={overview.edges}
              nodeMemos={{}}
              selectedId={null}
              onSelect={() => {}}
              onNodeMoved={() => {}}
              onOverviewNodeClick={openDoc}
              readOnly
            />
          </>
        ) : inMoc && activeDocPath ? (
          <MocViewer
            docPath={activeDocPath}
            nodeLabels={nodeLabels}
            onJumpTo={jumpToRef}
          />
        ) : doc && activeDocPath ? (
          <>
            <div className="canvas-toolbar">
              <span className="canvas-toolbar__title">{doc.title}</span>
              <div className="kind-tabs" role="tablist">
                {PER_DOC_KINDS.map((k) => {
                  const generated = !!doc.diagrams[k];
                  const active = doc.active_diagram === k;
                  return (
                    <button
                      key={k}
                      role="tab"
                      className={`kind-tab ${active ? "active" : ""}`}
                      onClick={() => switchKind(k)}
                      disabled={generatingKind !== null}
                      title={generated ? "전환" : "처음 선택 시 LLM으로 생성"}
                    >
                      <span>{KIND_LABELS[k]}</span>
                      {!generated && k !== "tree" && <span className="kind-tab__dot">·</span>}
                    </button>
                  );
                })}
              </div>
              {activeKind !== "tree" && !!doc.diagrams[activeKind] && (
                <button
                  className="kind-regen"
                  onClick={regenerateActive}
                  disabled={generatingKind !== null}
                  title={`${KIND_LABELS[activeKind]} 만 다시 생성`}
                >
                  {generatingKind === activeKind ? "…" : "↻"}
                </button>
              )}
              <button
                className="kind-regen kind-regen--all"
                onClick={regenerateAll}
                disabled={generatingKind !== null}
                title="본문이 변경됐을 때 — 트리·마인드맵·플로우 전체 재분석 (메모·하이라이트는 보존)"
              >
                {generatingKind !== null ? "분석 중…" : "⟲ 전체 재분석"}
              </button>
            </div>
            <Canvas
              nodes={displayNodes}
              edges={displayEdges}
              nodeMemos={memosAvailable ? doc.node_memos ?? {} : {}}
              selectedId={selectedNodeId}
              onSelect={setSelectedNodeId}
              onNodeMoved={onNodeMoved}
              diagramKind={activeKind}
            />
          </>
        ) : (
          <div className="placeholder">
            <h2>파일을 선택하세요</h2>
            <p>좌측 목록에서 PDF / Markdown 을 클릭하면 구조도가 생성됩니다.</p>
          </div>
        )}
      </main>

      <aside className="right-panel">
        <div className="right-panel__tabs" role="tablist">
          <button
            role="tab"
            className={`right-panel__tab ${rightTab === "memo" ? "active" : ""}`}
            onClick={() => setRightTab("memo")}
          >
            메모
          </button>
          <button
            role="tab"
            className={`right-panel__tab ${rightTab === "source" ? "active" : ""}`}
            onClick={() => setRightTab("source")}
          >
            원본
          </button>
        </div>
        <div className="right-panel__body">
          {rightTab === "memo" ? (
            memosAvailable ? (
              <MemoPanel
                docPath={activeDocPath}
                nodeId={selectedNodeId}
                nodeLabel={selectedNode?.label ?? null}
                nodeMemo={selectedMemo}
                nodeLabels={nodeLabels}
                onDocUpdated={setDocAndRefresh}
                onJumpTo={jumpToRef}
              />
            ) : (
              <div className="memo-panel memo-panel--empty">
                <p>메모는 트리·마인드맵 노드에서만 작성할 수 있어요.</p>
                <p className="hint">{KIND_LABELS[activeKind]} 은 별도 엔티티라 트리 메모와 매핑되지 않습니다.</p>
              </div>
            )
          ) : (
            <SourceViewer
              docPath={activeDocPath}
              docType={doc?.type ?? null}
              highlights={doc?.highlights ?? []}
              onDocUpdated={setDoc}
            />
          )}
        </div>
      </aside>

      <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <ErrorLogPanel open={errorLogOpen} onClose={() => setErrorLogOpen(false)} />
      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        files={workspace?.files ?? []}
        nodeLabels={nodeLabels}
        tags={tags}
        hasDoc={!!doc && !!activeDocPath}
        onOpenDoc={openDoc}
        onJumpToNode={jumpToRef}
        onOpenTag={openTag}
        onOpenOverview={() => openOverview()}
        onOpenInObsidian={openInObsidian}
        onOpenSettings={() => setSettingsOpen(true)}
        onSwitchKind={(k) => switchKind(k)}
        onBulkExportMd={bulkExportMd}
        onBulkGenerateDiagrams={bulkGenerateDiagrams}
        onVerifyOcr={verifyOcrOpen}
        hasActiveDoc={!!activeDocPath}
      />
      <OcrVerifyModal
        open={ocrVerifyOpen}
        busy={ocrVerifyBusy}
        error={ocrVerifyError}
        result={ocrVerifyResult}
        onClose={() => setOcrVerifyOpen(false)}
        onRerun={verifyOcrRun}
      />
      <BulkExportProgress
        open={bulkProgressOpen}
        status={bulkStatus}
        finalError={bulkFinalError}
        onClose={() => setBulkProgressOpen(false)}
      />
      <BulkDiagramProgress
        open={diagProgressOpen}
        status={diagStatus}
        finalError={diagFinalError}
        onClose={() => setDiagProgressOpen(false)}
      />
    </div>
  );
}

export default App;
