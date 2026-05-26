import { useEffect, useMemo, useRef, useState } from "react";

import { api } from "../lib/api";
import type { NodeLabel, TagSummary, WorkspaceFile } from "../lib/types";

export type CommandKind = "file" | "node" | "tag" | "action" | "semantic";

export interface CommandItem {
  kind: CommandKind;
  id: string;          // unique key
  label: string;       // primary display
  hint?: string;       // right-aligned small text
  keywords?: string;   // extra searchable text
  run: () => void;
}

interface Props {
  open: boolean;
  onClose: () => void;
  files: WorkspaceFile[];
  nodeLabels: NodeLabel[];
  tags: TagSummary[];
  hasDoc: boolean;
  onOpenDoc: (rel_path: string) => void;
  onJumpToNode: (rel_path: string, node_id: string) => void;
  onOpenTag: (tag: string) => void;
  onBulkExportMd: () => void;
  onBulkGenerateDiagrams: () => void;
  onVerifyOcr: () => void;
  hasActiveDoc: boolean;
  onOpenOverview: () => void;
  onOpenInObsidian: () => void;
  onOpenSettings: () => void;
  onSwitchKind: (kind: "tree" | "mindmap" | "flow") => void;
}

/**
 * Fuzzy match: every character of `query` must appear in `target` in order.
 * Returns a score — higher is better; 0 means no match.
 */
function fuzzyScore(query: string, target: string): number {
  if (!query) return 1;
  const q = query.toLowerCase();
  const t = target.toLowerCase();
  let qi = 0;
  let score = 0;
  let prevMatch = -2;
  let contig = 0;
  for (let ti = 0; ti < t.length && qi < q.length; ti++) {
    if (t[ti] === q[qi]) {
      // boost for start-of-word + contiguous matches
      if (ti === 0 || /[\s\/\-_.]/.test(t[ti - 1])) score += 3;
      else score += 1;
      if (ti === prevMatch + 1) {
        contig += 1;
        score += contig;
      } else {
        contig = 0;
      }
      prevMatch = ti;
      qi++;
    }
  }
  if (qi < q.length) return 0; // not all chars matched
  return score;
}

export function CommandPalette({
  open,
  onClose,
  files,
  nodeLabels,
  tags,
  hasDoc,
  onOpenDoc,
  onJumpToNode,
  onOpenTag,
  onBulkExportMd,
  onBulkGenerateDiagrams,
  onVerifyOcr,
  hasActiveDoc,
  onOpenOverview,
  onOpenInObsidian,
  onOpenSettings,
  onSwitchKind,
}: Props) {
  const [query, setQuery] = useState("");
  const [idx, setIdx] = useState(0);
  const [semItems, setSemItems] = useState<CommandItem[]>([]);
  const [semBusy, setSemBusy] = useState(false);
  const listRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const semSeqRef = useRef(0);

  useEffect(() => {
    if (open) {
      setQuery("");
      setIdx(0);
      setSemItems([]);
      setSemBusy(false);
      setTimeout(() => inputRef.current?.focus(), 30);
    }
  }, [open]);

  // debounced semantic search
  useEffect(() => {
    if (!open) return;
    const q = query.trim();
    if (q.length < 3) {
      setSemItems([]);
      setSemBusy(false);
      return;
    }
    const seq = ++semSeqRef.current;
    setSemBusy(true);
    const timer = setTimeout(async () => {
      try {
        const r = await api.searchSemantic(q, 6);
        if (seq !== semSeqRef.current) return;
        const items: CommandItem[] = r.results.map((s) => ({
          kind: "semantic",
          id: `sem:${s.rel_path}:${s.node_id}`,
          label: s.label || "(제목 없음)",
          hint: `${(s.score * 100).toFixed(0)}% · ${s.doc_title}`,
          keywords: `${s.label} ${s.doc_title} ${s.preview}`,
          run: () => onJumpToNode(s.rel_path, s.node_id),
        }));
        setSemItems(items);
      } catch {
        if (seq === semSeqRef.current) setSemItems([]);
      } finally {
        if (seq === semSeqRef.current) setSemBusy(false);
      }
    }, 350);
    return () => clearTimeout(timer);
  }, [query, open, onJumpToNode]);

  const actions = useMemo<CommandItem[]>(() => {
    const list: CommandItem[] = [
      {
        kind: "action",
        id: "action:overview",
        label: "워크스페이스 전체 보기",
        hint: "↗",
        keywords: "overview 📊",
        run: onOpenOverview,
      },
      {
        kind: "action",
        id: "action:obsidian",
        label: "Obsidian에서 현재 폴더 열기",
        hint: "🧭",
        keywords: "obsidian",
        run: onOpenInObsidian,
      },
      {
        kind: "action",
        id: "action:settings",
        label: "설정 열기",
        hint: "⚙︎",
        keywords: "settings 설정",
        run: onOpenSettings,
      },
      {
        kind: "action",
        id: "action:bulk-export-md",
        label: "전체 문서 .md로 자동 변환",
        hint: "📄",
        keywords: "bulk export md markdown convert hwp pptx docx 변환 자동",
        run: onBulkExportMd,
      },
      {
        kind: "action",
        id: "action:bulk-generate-diagrams",
        label: "전체 마인드맵 · 플로우차트 미리 생성",
        hint: "🕸",
        keywords: "bulk diagram generate mindmap flow 다이어그램 마인드맵 플로우 일괄",
        run: onBulkGenerateDiagrams,
      },
    ];
    if (hasActiveDoc) {
      list.push({
        kind: "action",
        id: "action:verify-ocr",
        label: "현재 문서 OCR 검증 (샘플 5 이미지)",
        hint: "🔍",
        keywords: "verify ocr check 검증 확인 스캔",
        run: onVerifyOcr,
      });
    }
    if (hasDoc) {
      list.push(
        { kind: "action", id: "action:tree", label: "다이어그램 → 트리", hint: "🌲", run: () => onSwitchKind("tree") },
        { kind: "action", id: "action:mindmap", label: "다이어그램 → 마인드맵", hint: "🕸", run: () => onSwitchKind("mindmap") },
        { kind: "action", id: "action:flow", label: "다이어그램 → 플로우차트", hint: "➡︎", run: () => onSwitchKind("flow") },
      );
    }
    return list;
  }, [hasDoc, onOpenOverview, onOpenInObsidian, onOpenSettings, onSwitchKind, onBulkExportMd, onBulkGenerateDiagrams, onVerifyOcr, hasActiveDoc]);

  const fileItems = useMemo<CommandItem[]>(
    () =>
      files.map((f) => ({
        kind: "file",
        id: `file:${f.rel_path}`,
        label: f.rel_path,
        hint: f.is_moc ? "MOC" : f.type.toUpperCase(),
        keywords: f.rel_path,
        run: () => onOpenDoc(f.rel_path),
      })),
    [files, onOpenDoc],
  );

  const nodeItems = useMemo<CommandItem[]>(
    () =>
      nodeLabels.map((n) => ({
        kind: "node",
        id: `node:${n.label}`,
        label: n.label,
        hint: n.rel_paths.length > 1 ? `${n.rel_paths.length}개 문서` : n.rel_paths[0]?.split("/").slice(-1)[0] ?? "",
        keywords: n.label,
        run: () => {
          if (n.rel_paths[0]) onOpenDoc(n.rel_paths[0]);
        },
      })),
    [nodeLabels, onOpenDoc],
  );

  const tagItems = useMemo<CommandItem[]>(
    () =>
      tags.map((t) => ({
        kind: "tag",
        id: `tag:${t.tag}`,
        label: `#${t.display}`,
        hint: `${t.count}`,
        keywords: t.tag + " " + t.display,
        run: () => onOpenTag(t.tag),
      })),
    [tags, onOpenTag],
  );

  const all = useMemo(() => [...actions, ...fileItems, ...nodeItems, ...tagItems], [
    actions,
    fileItems,
    nodeItems,
    tagItems,
  ]);

  const ranked = useMemo(() => {
    const q = query.trim();
    if (!q) {
      // default order: actions → recent files → everything
      return all.slice(0, 60);
    }
    const scored = all
      .map((item) => {
        const s = Math.max(
          fuzzyScore(q, item.label),
          item.keywords ? fuzzyScore(q, item.keywords) : 0,
        );
        return { item, score: s };
      })
      .filter((x) => x.score > 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, 50)
      .map((x) => x.item);
    // drop semantic results that duplicate a fuzzy-matched node by id
    const seenIds = new Set(scored.map((i) => i.id));
    const sem = semItems.filter((i) => !seenIds.has(i.id));
    return [...scored, ...sem];
  }, [all, query, semItems]);

  useEffect(() => {
    setIdx(0);
  }, [query]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        setIdx((i) => Math.min(i + 1, Math.max(0, ranked.length - 1)));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setIdx((i) => Math.max(i - 1, 0));
      } else if (e.key === "Enter") {
        e.preventDefault();
        const hit = ranked[idx];
        if (hit) {
          onClose();
          hit.run();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose, ranked, idx]);

  // scroll active into view
  useEffect(() => {
    const el = listRef.current?.querySelector<HTMLDivElement>(`[data-i="${idx}"]`);
    el?.scrollIntoView({ block: "nearest" });
  }, [idx]);

  if (!open) return null;

  return (
    <div className="cmdp-overlay" onClick={onClose}>
      <div className="cmdp" onClick={(e) => e.stopPropagation()}>
        <input
          ref={inputRef}
          className="cmdp__input"
          value={query}
          placeholder="파일 · 노드 · 태그 · 명령 검색"
          onChange={(e) => setQuery(e.target.value)}
          spellCheck={false}
        />
        <div className="cmdp__hint">
          ↑↓ 이동 · Enter 실행 · Esc 닫기 · <kbd>⌘P</kbd> 토글
          {semBusy && <span className="cmdp__sem-busy"> · 의미 검색 중…</span>}
        </div>
        <div className="cmdp__list" ref={listRef}>
          {ranked.length === 0 && !semBusy && (
            <div className="cmdp__empty">결과 없음</div>
          )}
          {ranked.map((item, i) => (
            <div
              key={item.id}
              data-i={i}
              className={`cmdp__row cmdp__row--${item.kind} ${i === idx ? "active" : ""}`}
              onMouseEnter={() => setIdx(i)}
              onClick={() => {
                onClose();
                item.run();
              }}
            >
              <span className={`cmdp__kind cmdp__kind--${item.kind}`}>
                {item.kind === "file"
                  ? "📄"
                  : item.kind === "node"
                  ? "◉"
                  : item.kind === "tag"
                  ? "#"
                  : item.kind === "semantic"
                  ? "✨"
                  : "⌘"}
              </span>
              <span className="cmdp__label">{item.label}</span>
              {item.hint && <span className="cmdp__hint-right">{item.hint}</span>}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
