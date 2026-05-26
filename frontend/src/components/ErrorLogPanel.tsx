import { useEffect, useMemo, useState } from "react";

import {
  clearErrors,
  copyToClipboard,
  formatEntry,
  subscribe,
  type ErrorEntry,
} from "../lib/errorLog";

interface Props {
  open: boolean;
  onClose: () => void;
}

export function ErrorLogPanel({ open, onClose }: Props) {
  const [entries, setEntries] = useState<ErrorEntry[]>([]);
  const [copiedAll, setCopiedAll] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  useEffect(() => {
    return subscribe(setEntries);
  }, []);

  const reversed = useMemo(() => entries.slice().reverse(), [entries]);

  if (!open) return null;

  const copyAll = async () => {
    const text = reversed.map(formatEntry).join("\n\n");
    if (await copyToClipboard(text || "(비어있음)")) {
      setCopiedAll(true);
      setTimeout(() => setCopiedAll(false), 1500);
    }
  };

  const copyOne = async (entry: ErrorEntry) => {
    if (await copyToClipboard(formatEntry(entry))) {
      setCopiedId(entry.id);
      setTimeout(() => setCopiedId((cur) => (cur === entry.id ? null : cur)), 1500);
    }
  };

  const toggleExpand = (id: string) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal error-log-modal" onClick={(e) => e.stopPropagation()}>
        <div className="error-log-modal__header">
          <h2>⚠ 에러 로그 ({entries.length})</h2>
          <div className="error-log-modal__actions">
            <button className="ai-modal__btn-secondary" onClick={copyAll}>
              {copiedAll ? "복사됨" : "전체 복사"}
            </button>
            <button className="ai-modal__btn-secondary" onClick={() => clearErrors()}>
              지우기
            </button>
          </div>
        </div>
        <div className="error-log-modal__body">
          {entries.length === 0 ? (
            <p className="hint">에러 없음.</p>
          ) : (
            <ul className="error-log__list">
              {reversed.map((e) => {
                const hasDetail = !!e.detail && Object.keys(e.detail).length > 0;
                const hasStack = !!e.stack;
                const isOpen = expanded.has(e.id);
                return (
                  <li key={e.id} className="error-log__item">
                    <div className="error-log__row">
                      <div className="error-log__meta">
                        <span className="error-log__time">
                          {new Date(e.ts).toLocaleTimeString()}
                        </span>
                        {e.source && (
                          <span className="error-log__source">[{e.source}]</span>
                        )}
                      </div>
                      <div className="error-log__row-actions">
                        {(hasDetail || hasStack) && (
                          <button
                            className="error-log__btn"
                            onClick={() => toggleExpand(e.id)}
                            title="상세 정보"
                          >
                            {isOpen ? "접기" : "자세히"}
                          </button>
                        )}
                        <button
                          className="error-log__btn"
                          onClick={() => copyOne(e)}
                          title="이 에러만 복사"
                        >
                          {copiedId === e.id ? "복사됨" : "복사"}
                        </button>
                      </div>
                    </div>
                    <div className="error-log__message">{e.message}</div>
                    {isOpen && hasDetail && (
                      <pre className="error-log__detail">
                        {JSON.stringify(e.detail, null, 2)}
                      </pre>
                    )}
                    {isOpen && hasStack && (
                      <pre className="error-log__stack">{e.stack}</pre>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
        <div className="modal__footer">
          <button onClick={onClose}>닫기</button>
        </div>
      </div>
    </div>
  );
}
