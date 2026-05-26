import type { api } from "../lib/api";

type Status = Awaited<ReturnType<typeof api.bulkGenerateStatus>>;

interface Props {
  open: boolean;
  status: Status | null;
  finalError: string | null;
  onClose: () => void;
}

function elapsed(start: number, end: number): string {
  if (!start) return "";
  const e = (end || Math.floor(Date.now() / 1000)) - start;
  const m = Math.floor(e / 60);
  const s = e % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function BulkDiagramProgress({ open, status, finalError, onClose }: Props) {
  if (!open) return null;

  const fileTotal = status?.files_total ?? 0;
  const fileDone = status?.files_done ?? 0;
  const filePct = fileTotal > 0 ? (fileDone / fileTotal) * 100 : 0;
  const isRunning = status?.running ?? false;

  return (
    <div className="modal-overlay" onClick={isRunning ? undefined : onClose}>
      <div className="modal bulk-progress" onClick={(e) => e.stopPropagation()}>
        <div className="bulk-progress__header">
          <h2>{isRunning ? "🕸 다이어그램 일괄 생성 중" : "🕸 다이어그램 생성 결과"}</h2>
          <span className="bulk-progress__elapsed">
            {status && elapsed(status.started_at, status.finished_at)}
          </span>
        </div>

        <div className="bulk-progress__bar-wrap">
          <div className="bulk-progress__bar-label">
            문서 {fileDone} / {fileTotal}
          </div>
          <div className="bulk-progress__bar">
            <div className="bulk-progress__bar-fill" style={{ width: `${filePct}%` }} />
          </div>
        </div>

        {status?.current_file && (
          <div className="bulk-progress__current">
            <span className="bulk-progress__label">
              {status.current_kind === "flow" ? "플로우 LLM 호출" :
               status.current_kind === "mindmap" ? "마인드맵 레이아웃" : "처리 중"}
            </span>
            <code title={status.current_file}>{status.current_file}</code>
          </div>
        )}

        <div className="bulk-progress__counts">
          <span>
            <strong className="bulk-progress__count--exported">{status?.generated ?? 0}</strong>
            <small>신규 생성</small>
          </span>
          <span>
            <strong>{status?.skipped_existing ?? 0}</strong>
            <small>건너뜀</small>
          </span>
          <span>
            <strong className={status?.failed?.length ? "bulk-progress__count--failed" : ""}>
              {status?.failed?.length ?? 0}
            </strong>
            <small>실패</small>
          </span>
        </div>

        {status?.last_action && (
          <div className="bulk-progress__last">
            <small>{status.last_action}</small>
          </div>
        )}

        {finalError && !isRunning && (
          <div className="bulk-progress__error">{finalError}</div>
        )}

        {status?.failed && status.failed.length > 0 && !isRunning && (
          <details className="bulk-progress__failed">
            <summary>실패 목록 ({status.failed.length})</summary>
            <ul>
              {status.failed.slice(0, 30).map((f, i) => (
                <li key={i}>
                  <code>{f.rel_path}</code> — {f.error.slice(0, 120)}
                </li>
              ))}
              {status.failed.length > 30 && <li>… (외 {status.failed.length - 30}건)</li>}
            </ul>
          </details>
        )}

        <div className="bulk-progress__footer">
          {isRunning ? (
            <small className="bulk-progress__hint">
              플로우 1건당 LLM 호출 ~30초. 문서 수 × 30초 정도 소요. 백엔드 작업이라 앱 닫아도 계속됩니다.
            </small>
          ) : (
            <button onClick={onClose}>닫기</button>
          )}
        </div>
      </div>
    </div>
  );
}
