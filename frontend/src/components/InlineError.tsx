import { useState } from "react";

import { copyToClipboard, formatEntry, type ErrorEntry } from "../lib/errorLog";

interface Props {
  /** Plain text to display. Always shown. */
  message: string;
  /** Structured entry — when present, enables full-detail copy and "자세히". */
  entry?: ErrorEntry | null;
  onDismiss?: () => void;
  onOpenLog?: () => void;
}

export function InlineError({ message, entry, onDismiss, onOpenLog }: Props) {
  const [copied, setCopied] = useState(false);

  const onCopy = async () => {
    const text = entry ? formatEntry(entry) : message;
    if (await copyToClipboard(text)) {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    }
  };

  return (
    <div className="error-box error-box--rich">
      <div className="error-box__header">
        <span className="error-box__icon" aria-hidden>⚠</span>
        {entry?.source && (
          <span className="error-box__source">[{entry.source}]</span>
        )}
        <div className="error-box__actions">
          <button className="error-box__btn" onClick={onCopy} title="에러 전체 복사">
            {copied ? "복사됨" : "복사"}
          </button>
          {entry && onOpenLog && (
            <button className="error-box__btn" onClick={onOpenLog} title="에러 로그 열기">
              자세히
            </button>
          )}
          {onDismiss && (
            <button
              className="error-box__btn error-box__btn--close"
              onClick={onDismiss}
              title="닫기"
              aria-label="닫기"
            >
              ✕
            </button>
          )}
        </div>
      </div>
      <div className="error-box__message">{message}</div>
    </div>
  );
}
