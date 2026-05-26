import { useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import remarkGfm from "remark-gfm";

import { api } from "../lib/api";
import type { DocumentPayload, Highlight } from "../lib/types";

const COLORS = ["yellow", "green", "pink", "blue"] as const;
const CONTEXT = 20;

interface Props {
  docPath: string | null;
  docType: string | null;
  highlights: Highlight[];
  onDocUpdated: (doc: DocumentPayload) => void;
}

interface Mark {
  start: number;
  end: number;
  color: string;
  id: string;
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function resolveMarks(source: string, highlights: Highlight[]): Mark[] {
  const marks: Mark[] = [];
  for (const hl of highlights) {
    const needle = (hl.prefix || "") + hl.text + (hl.suffix || "");
    let idx = needle ? source.indexOf(needle) : -1;
    let start: number;
    let end: number;
    if (idx >= 0) {
      start = idx + (hl.prefix?.length ?? 0);
      end = start + hl.text.length;
    } else {
      // fallback: direct text match
      const bare = source.indexOf(hl.text);
      if (bare < 0) continue;
      start = bare;
      end = bare + hl.text.length;
    }
    marks.push({ start, end, color: hl.color, id: hl.id });
  }
  // sort by start, drop overlaps (keep earliest)
  marks.sort((a, b) => a.start - b.start);
  const out: Mark[] = [];
  let cursor = -1;
  for (const m of marks) {
    if (m.start >= cursor) {
      out.push(m);
      cursor = m.end;
    }
  }
  return out;
}

function applyHighlightsToMarkdown(source: string, highlights: Highlight[]): string {
  const marks = resolveMarks(source, highlights);
  if (marks.length === 0) return source;
  let out = "";
  let cursor = 0;
  for (const m of marks) {
    out += source.slice(cursor, m.start);
    const span = source.slice(m.start, m.end);
    out += `<mark class="hl hl-${m.color}" data-hl-id="${m.id}">${escapeHtml(span)}</mark>`;
    cursor = m.end;
  }
  out += source.slice(cursor);
  return out;
}

function PlainWithHighlights({
  source,
  highlights,
  onHighlightClick,
}: {
  source: string;
  highlights: Highlight[];
  onHighlightClick: (id: string) => void;
}) {
  const marks = useMemo(() => resolveMarks(source, highlights), [source, highlights]);
  if (marks.length === 0) return <>{source}</>;
  const parts: React.ReactNode[] = [];
  let cursor = 0;
  for (const m of marks) {
    if (cursor < m.start) parts.push(source.slice(cursor, m.start));
    parts.push(
      <mark
        key={m.id}
        className={`hl hl-${m.color}`}
        data-hl-id={m.id}
        onClick={(e) => {
          e.stopPropagation();
          onHighlightClick(m.id);
        }}
      >
        {source.slice(m.start, m.end)}
      </mark>,
    );
    cursor = m.end;
  }
  if (cursor < source.length) parts.push(source.slice(cursor));
  return <>{parts}</>;
}

export function SourceViewer({ docPath, docType, highlights, onDocUpdated }: Props) {
  const [content, setContent] = useState<string>("");
  const [renderAs, setRenderAs] = useState<"markdown" | "text">("markdown");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [popup, setPopup] = useState<{ x: number; y: number; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const bodyRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!docPath) {
      setContent("");
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .documentSource(docPath)
      .then((r) => {
        if (cancelled) return;
        setContent(r.content);
        setRenderAs(r.render_as);
      })
      .catch((e: any) => !cancelled && setError(e.message ?? String(e)))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [docPath]);

  // detect selection and place popup
  useEffect(() => {
    const onMouseUp = () => {
      const sel = window.getSelection();
      if (!sel || sel.isCollapsed) {
        setPopup(null);
        return;
      }
      const text = sel.toString().trim();
      if (!text) {
        setPopup(null);
        return;
      }
      const range = sel.getRangeAt(0);
      const container = bodyRef.current;
      if (!container || !container.contains(range.commonAncestorContainer)) {
        // selection not within viewer
        return;
      }
      const rect = range.getBoundingClientRect();
      const bodyRect = container.getBoundingClientRect();
      setPopup({
        x: rect.left + rect.width / 2 - bodyRect.left,
        y: rect.top - bodyRect.top - 8,
        text,
      });
    };
    const onMouseDownOutside = (e: MouseEvent) => {
      const container = bodyRef.current;
      if (!container) return;
      if (!(e.target instanceof Node) || !container.contains(e.target)) {
        setPopup(null);
      }
    };
    document.addEventListener("mouseup", onMouseUp);
    document.addEventListener("mousedown", onMouseDownOutside);
    return () => {
      document.removeEventListener("mouseup", onMouseUp);
      document.removeEventListener("mousedown", onMouseDownOutside);
    };
  }, []);

  const saveHighlight = async (color: string) => {
    if (!docPath || !popup) return;
    const { text } = popup;
    // locate text in source, collect 20 chars of context on each side
    const idx = content.indexOf(text);
    if (idx < 0) {
      setError("선택한 텍스트가 원본과 맞지 않아요 (마크다운 형식 경계선 넘나드는 선택 불가).");
      setPopup(null);
      return;
    }
    const prefix = content.slice(Math.max(0, idx - CONTEXT), idx);
    const suffix = content.slice(idx + text.length, idx + text.length + CONTEXT);
    setBusy(true);
    try {
      const r = await api.addHighlight({
        rel_path: docPath,
        text,
        prefix,
        suffix,
        color,
      });
      onDocUpdated(r.document);
      setPopup(null);
      // clear selection visually
      window.getSelection()?.removeAllRanges();
    } catch (e: any) {
      setError(e.message ?? String(e));
    } finally {
      setBusy(false);
    }
  };

  const deleteHighlight = async (id: string) => {
    if (!docPath) return;
    if (!confirm("하이라이트를 삭제할까요?")) return;
    setBusy(true);
    try {
      const doc = await api.deleteHighlight(docPath, id);
      onDocUpdated(doc);
    } catch (e: any) {
      setError(e.message ?? String(e));
    } finally {
      setBusy(false);
    }
  };

  const onBodyClick = (e: React.MouseEvent) => {
    const target = e.target as HTMLElement;
    if (target.tagName === "MARK" && target.dataset.hlId) {
      deleteHighlight(target.dataset.hlId);
    }
  };

  const processedMd = useMemo(
    () => (renderAs === "markdown" ? applyHighlightsToMarkdown(content, highlights) : content),
    [content, highlights, renderAs],
  );

  if (!docPath) {
    return (
      <div className="source-viewer source-viewer--empty">
        <p>문서를 선택하면 원본이 여기에 표시됩니다.</p>
      </div>
    );
  }

  if (loading) return <div className="source-viewer source-viewer--empty"><p>불러오는 중…</p></div>;

  return (
    <div className="source-viewer">
      <div className="source-viewer__meta">
        <span>{docType?.toUpperCase()}</span>
        <span>·</span>
        <span title={docPath}>{docPath.split("/").slice(-1)[0]}</span>
        {highlights.length > 0 && (
          <>
            <span>·</span>
            <span>하이라이트 {highlights.length}</span>
          </>
        )}
      </div>
      {error && <div className="error-box" style={{ margin: 0 }}>{error}</div>}
      <div className="source-viewer__body" ref={bodyRef} onClick={onBodyClick}>
        {renderAs === "markdown" ? (
          <div className="markdown-body">
            <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeRaw]}>
              {processedMd}
            </ReactMarkdown>
          </div>
        ) : (
          <pre className="source-viewer__pre">
            <PlainWithHighlights
              source={content}
              highlights={highlights}
              onHighlightClick={deleteHighlight}
            />
          </pre>
        )}
        {popup && (
          <div
            className="highlight-popup"
            style={{ left: popup.x, top: popup.y }}
            onMouseDown={(e) => e.preventDefault()} // keep selection during click
          >
            {COLORS.map((c) => (
              <button
                key={c}
                className={`highlight-popup__swatch hl-${c}`}
                onClick={() => saveHighlight(c)}
                disabled={busy}
                title={c}
                aria-label={`${c} 하이라이트`}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
