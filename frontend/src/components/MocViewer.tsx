import { useEffect, useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import remarkGfm from "remark-gfm";

import { api } from "../lib/api";
import type { NodeLabel } from "../lib/types";

interface Props {
  docPath: string;
  nodeLabels: NodeLabel[];
  onJumpTo: (rel_path: string, node_id?: string) => void;
}

const WIKILINK_RE = /\[\[([^\[\]\n]+?)\]\]/g;

export function MocViewer({ docPath, nodeLabels, onJumpTo }: Props) {
  const [raw, setRaw] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .documentSource(docPath)
      .then((r) => {
        if (!cancelled) setRaw(r.content);
      })
      .catch((e: any) => !cancelled && setError(e.message ?? String(e)))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [docPath]);

  // Pre-process wikilinks into real links so rehype-raw can render them as
  // clickable anchors with data attributes we resolve on click.
  const processed = useMemo(() => {
    return raw.replace(WIKILINK_RE, (_m, target: string) => {
      const clean = target.trim().split("|")[0].trim();
      return `<a href="#moc-link" class="moc-wikilink" data-target="${escapeAttr(clean)}">${escapeHtml(clean)}</a>`;
    });
  }, [raw]);

  const onClickBody = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = (e.target as HTMLElement).closest("a.moc-wikilink");
    if (!el) return;
    e.preventDefault();
    const target = (el as HTMLElement).dataset.target || "";
    if (!target) return;
    // resolve target: find a matching node label across the workspace
    const match = nodeLabels.find((n) => n.label.toLowerCase() === target.toLowerCase());
    if (!match) {
      // unresolved — could offer to create. For now just ignore.
      return;
    }
    // jump to the first doc that has this label
    onJumpTo(match.rel_paths[0]);
  };

  if (loading) {
    return (
      <div className="moc-viewer moc-viewer--empty">
        <p>MOC 불러오는 중…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="moc-viewer">
        <div className="error-box">{error}</div>
      </div>
    );
  }

  return (
    <div className="moc-viewer">
      <div className="canvas-toolbar">
        <span className="canvas-toolbar__title">🗂 MOC</span>
        <span className="canvas-toolbar__hint">
          {docPath} · [[링크]] 클릭으로 연결된 노드로 이동
        </span>
      </div>
      <div className="moc-viewer__body markdown-body" onClick={onClickBody}>
        <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeRaw]}>
          {processed}
        </ReactMarkdown>
      </div>
    </div>
  );
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeAttr(s: string): string {
  return escapeHtml(s).replace(/\n/g, " ");
}
