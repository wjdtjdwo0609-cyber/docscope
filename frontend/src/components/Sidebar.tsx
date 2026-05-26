import { open } from "@tauri-apps/plugin-dialog";
import { useMemo, useState } from "react";

import { api } from "../lib/api";
import type { TagSummary, WorkspaceFile, WorkspaceInfo } from "../lib/types";

interface TreeNode {
  name: string;
  path: string;
  children: TreeNode[];
  file?: WorkspaceFile;
}

function buildTree(files: WorkspaceFile[]): TreeNode {
  const root: TreeNode = { name: "", path: "", children: [] };
  const sorted = [...files].sort((a, b) => a.rel_path.localeCompare(b.rel_path));
  for (const f of sorted) {
    const parts = f.rel_path.split("/");
    let cur = root;
    for (let i = 0; i < parts.length - 1; i++) {
      const joined = parts.slice(0, i + 1).join("/");
      let child = cur.children.find((c) => c.name === parts[i] && !c.file);
      if (!child) {
        child = { name: parts[i], path: joined, children: [] };
        cur.children.push(child);
      }
      cur = child;
    }
    cur.children.push({
      name: parts[parts.length - 1],
      path: f.rel_path,
      children: [],
      file: f,
    });
  }
  // directories before files, each sorted alphabetically
  const sort = (n: TreeNode) => {
    n.children.sort((a, b) => {
      if (!!a.file === !!b.file) return a.name.localeCompare(b.name);
      return a.file ? 1 : -1;
    });
    for (const c of n.children) if (!c.file) sort(c);
  };
  sort(root);
  return root;
}

interface Props {
  workspace: WorkspaceInfo | null;
  onWorkspaceChanged: (ws: WorkspaceInfo) => void;
  activeDocPath: string | null;
  overviewMode: boolean;
  tags: TagSummary[];
  onOpenDoc: (rel_path: string) => void;
  onOpenOverview: (folder?: string) => void;
  onOpenInObsidian: () => void;
  onOpenTag: (tag: string) => void;
  onPromoteTag: (tag: TagSummary) => void;
  onOpenSettings: () => void;
  onOpenErrorLog: () => void;
  onBulkExportMd: () => void;
  onBulkGenerateDiagrams: () => void;
  errorCount: number;
  onImportedUrl: (rel_path: string, workspace: WorkspaceInfo) => void;
}

export function Sidebar({
  workspace,
  onWorkspaceChanged,
  activeDocPath,
  overviewMode,
  onOpenDoc,
  onOpenOverview,
  onOpenInObsidian,
  onOpenTag,
  onPromoteTag,
  onOpenSettings,
  onOpenErrorLog,
  onBulkExportMd,
  onBulkGenerateDiagrams,
  errorCount,
  onImportedUrl,
  tags,
}: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const [urlDialogOpen, setUrlDialogOpen] = useState(false);

  const tree = useMemo(() => buildTree(workspace?.files ?? []), [workspace]);
  const totalFiles = workspace?.files?.length ?? 0;
  const convertedCount = workspace?.files?.filter((f) => f.converted).length ?? 0;

  const pickFolder = async () => {
    const chosen = await open({ directory: true, multiple: false });
    if (!chosen || typeof chosen !== "string") return;
    setBusy(true);
    setError(null);
    try {
      const info = await api.openWorkspace(chosen);
      onWorkspaceChanged(info);
    } catch (e: any) {
      setError(e.message ?? String(e));
    } finally {
      setBusy(false);
    }
  };

  const refresh = async () => {
    setBusy(true);
    try {
      const info = await api.refreshWorkspace();
      onWorkspaceChanged(info);
    } catch (e: any) {
      setError(e.message ?? String(e));
    } finally {
      setBusy(false);
    }
  };

  const submitUrl = async (url: string) => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.importUrl(url);
      onImportedUrl(res.rel_path, res.workspace);
      setUrlDialogOpen(false);
    } catch (e: any) {
      setError(e.message ?? String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <aside className="sidebar">
      <div className="sidebar__header">
        <h1>DocScope</h1>
        <div style={{ display: "flex", gap: 4 }}>
          <button
            className={`icon-btn ${errorCount > 0 ? "icon-btn--alert" : ""}`}
            onClick={onOpenErrorLog}
            title={errorCount > 0 ? `에러 로그 (${errorCount}개)` : "에러 로그"}
          >
            ⚠{errorCount > 0 ? ` ${errorCount}` : ""}
          </button>
          <button className="icon-btn" onClick={onOpenSettings} title="설정">⚙︎</button>
        </div>
      </div>

      {!workspace?.path ? (
        <>
          <button className="primary-btn" onClick={pickFolder} disabled={busy}>
            {busy ? "여는 중…" : "폴더 열기"}
          </button>
          {(workspace?.recent ?? []).length > 0 && (
            <div className="recent">
              <div className="recent__title">최근 워크스페이스</div>
              <ul>
                {workspace!.recent!.map((r) => (
                  <li key={r.path}>
                    <button
                      className="recent__item"
                      title={r.path}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          onWorkspaceChanged(await api.openWorkspace(r.path));
                        } catch (e: any) {
                          setError(e.message ?? String(e));
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      {r.path.split("/").slice(-1)[0] || r.path}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {error && <div className="error-box">{error}</div>}
        </>
      ) : (
        <>
          <div className="workspace-header">
            <div className="workspace-header__title" title={workspace.path}>
              📁 {workspace.name ?? workspace.path.split("/").slice(-1)[0]}
            </div>
            <div className="workspace-header__actions">
              <button className="icon-btn" onClick={refresh} title="새로고침" disabled={busy}>⟳</button>
              <button className="icon-btn" onClick={pickFolder} title="폴더 변경">⇄</button>
            </div>
          </div>

          <button
            className={`overview-btn ${overviewMode ? "active" : ""}`}
            onClick={() => onOpenOverview()}
            title="모든 변환된 문서를 한 캔버스에서 보기"
          >
            📊 전체 보기 ({convertedCount}/{totalFiles})
          </button>

          <button
            className="overview-btn"
            onClick={onOpenInObsidian}
            title="Obsidian에서 이 워크스페이스 폴더를 Vault로 열기 — 그래프 뷰·위키링크 네이티브 기능 그대로 사용"
          >
            🧭 Obsidian에서 열기
          </button>

          <button
            className="overview-btn"
            onClick={() => setUrlDialogOpen(true)}
            title="URL을 가져와 마크다운 파일로 저장"
            disabled={busy}
          >
            🔗 URL 가져오기
          </button>

          <button
            className="overview-btn"
            onClick={onBulkExportMd}
            title="워크스페이스의 모든 HWP/PPTX/DOCX/RTF/ODT 문서를 스캔해서 자동으로 .md 파일로 변환 (기존 .md는 건드리지 않음)"
          >
            📄 전체 .md로 변환
          </button>

          <button
            className="overview-btn"
            onClick={onBulkGenerateDiagrams}
            title="모든 변환된 문서에 대해 마인드맵과 플로우차트를 미리 생성. 1회성 작업 — 이미 생성된 다이어그램은 건너뜀. 플로우는 LLM 호출이라 문서당 약 30초."
          >
            🕸 전체 다이어그램 생성
          </button>

          {error && <div className="error-box">{error}</div>}

          <div className="tree" role="tree">
            {tree.children.length === 0 && (
              <div className="tree__empty">지원되는 파일이 없어요 (PDF / MD / TXT / DOCX).</div>
            )}
            {tree.children.map((child) => (
              <TreeEntry
                key={child.path || child.name}
                node={child}
                depth={0}
                collapsed={collapsed}
                setCollapsed={setCollapsed}
                activePath={activeDocPath}
                onOpen={onOpenDoc}
                onOverview={onOpenOverview}
              />
            ))}
          </div>

          {tags.length > 0 && (
            <div className="tags-panel">
              <div className="tags-panel__title">태그 ({tags.length})</div>
              <div className="tags-panel__chips">
                {tags.slice(0, 40).map((t) => (
                  <span key={t.tag} className="tag-chip-wrap">
                    <button
                      className="tag-chip"
                      onClick={() => onOpenTag(t.tag)}
                      title={`${t.count}개 위치`}
                    >
                      #{t.display} <span className="tag-chip__count">{t.count}</span>
                    </button>
                    {t.count >= 3 && (
                      <button
                        className="tag-chip__promote"
                        onClick={() => onPromoteTag(t)}
                        title={`#${t.display} 를 MOC로 승급 — ${t.count}개 노드로 새 .moc.md 생성`}
                        aria-label="MOC로 승급"
                      >
                        +
                      </button>
                    )}
                  </span>
                ))}
              </div>
            </div>
          )}
        </>
      )}
      {urlDialogOpen && (
        <UrlDialog busy={busy} onClose={() => setUrlDialogOpen(false)} onSubmit={submitUrl} />
      )}
    </aside>
  );
}

function UrlDialog({
  busy,
  onClose,
  onSubmit,
}: {
  busy: boolean;
  onClose: () => void;
  onSubmit: (url: string) => void;
}) {
  const [url, setUrl] = useState("");
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ minWidth: 420 }}>
        <h2>URL 가져오기</h2>
        <p className="hint">
          웹페이지 본문을 마크다운으로 추출해 워크스페이스 루트에 저장합니다.
        </p>
        <input
          type="text"
          autoFocus
          placeholder="https://example.com/article"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && url.trim() && !busy) onSubmit(url.trim());
            if (e.key === "Escape") onClose();
          }}
          style={{
            border: "1px solid var(--border)",
            background: "var(--panel)",
            color: "var(--text)",
            borderRadius: "var(--r-md)",
            padding: "10px 12px",
            fontSize: 13,
          }}
        />
        <div className="modal__footer">
          <button
            onClick={onClose}
            style={{ background: "transparent", color: "var(--text)", border: "1px solid var(--border)" }}
          >
            취소
          </button>
          <button disabled={!url.trim() || busy} onClick={() => onSubmit(url.trim())}>
            {busy ? "가져오는 중…" : "가져오기"}
          </button>
        </div>
      </div>
    </div>
  );
}

interface EntryProps {
  node: TreeNode;
  depth: number;
  collapsed: Record<string, boolean>;
  setCollapsed: (v: Record<string, boolean>) => void;
  activePath: string | null;
  onOpen: (rel_path: string) => void;
  onOverview: (folder?: string) => void;
}

function TreeEntry({ node, depth, collapsed, setCollapsed, activePath, onOpen, onOverview }: EntryProps) {
  const isFile = !!node.file;
  const isActive = isFile && activePath === node.path;
  const toggle = () => setCollapsed({ ...collapsed, [node.path]: !collapsed[node.path] });

  if (isFile) {
    const f = node.file!;
    const typeIcon = f.is_moc ? "🗂" : f.type === "pdf" ? "📕" : "📄";
    return (
      <div
        className={`tree-row tree-row--file ${isActive ? "active" : ""} ${f.is_moc ? "tree-row--moc" : ""}`}
        style={{ paddingLeft: 8 + depth * 14 }}
        onClick={() => onOpen(node.path)}
        role="treeitem"
      >
        <span className="tree-row__icon">{typeIcon}</span>
        <span className="tree-row__label">{node.name}</span>
        {!f.is_moc && (
          <span
            className={`status-dot status-dot--${f.converted ? "on" : "off"}`}
            title={f.converted ? "변환됨" : "아직 변환되지 않음"}
          />
        )}
      </div>
    );
  }

  const isCollapsed = collapsed[node.path];
  return (
    <>
      <div
        className="tree-row tree-row--dir"
        style={{ paddingLeft: 4 + depth * 14 }}
        onClick={toggle}
        role="treeitem"
      >
        <span className="tree-row__caret">{isCollapsed ? "▸" : "▾"}</span>
        <span className="tree-row__icon">📂</span>
        <span className="tree-row__label">{node.name}</span>
        <button
          className="tree-row__overview"
          title="이 폴더만 전체 보기"
          onClick={(e) => {
            e.stopPropagation();
            onOverview(node.path);
          }}
        >
          📊
        </button>
      </div>
      {!isCollapsed &&
        node.children.map((c) => (
          <TreeEntry
            key={c.path || c.name}
            node={c}
            depth={depth + 1}
            collapsed={collapsed}
            setCollapsed={setCollapsed}
            activePath={activePath}
            onOpen={onOpen}
            onOverview={onOverview}
          />
        ))}
    </>
  );
}
