import type { api } from "../lib/api";

type Status = Awaited<ReturnType<typeof api.bulkExportStatus>>;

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

export function BulkExportProgress({ open, status, finalError, onClose }: Props) {
  if (!open) return null;

  const fileTotal = status?.files_total ?? 0;
  const fileDone = status?.files_done ?? 0;
  const filePct = fileTotal > 0 ? (fileDone / fileTotal) * 100 : 0;
  const imgTotal = status?.current_image_total ?? 0;
  const imgIdx = status?.current_image ?? 0;
  const imgPct = imgTotal > 0 ? (imgIdx / imgTotal) * 100 : 0;
  const isRunning = status?.running ?? false;

  return (
    <div className="modal-overlay" onClick={isRunning ? undefined : onClose}>
      <div className="modal bulk-progress" onClick={(e) => e.stopPropagation()}>
        <div className="bulk-progress__header">
          <h2>{isRunning ? "📄 .md 변환 진행중" : "📄 .md 변환 결과"}</h2>
          <span className="bulk-progress__elapsed">
            {status && elapsed(status.started_at, status.finished_at)}
          </span>
        </div>

        <div className="bulk-progress__bar-wrap">
          <div className="bulk-progress__bar-label">
            파일 {fileDone} / {fileTotal}
          </div>
          <div className="bulk-progress__bar">
            <div className="bulk-progress__bar-fill" style={{ width: `${filePct}%` }} />
          </div>
        </div>

        {imgTotal > 0 && (
          <div className="bulk-progress__bar-wrap">
            <div className="bulk-progress__bar-label">
              현재 파일 이미지 OCR · {imgIdx} / {imgTotal}
            </div>
            <div className="bulk-progress__bar bulk-progress__bar--sub">
              <div className="bulk-progress__bar-fill" style={{ width: `${imgPct}%` }} />
            </div>
          </div>
        )}

        {status?.current_file && (
          <div className="bulk-progress__current">
            <span className="bulk-progress__label">처리 중</span>
            <code title={status.current_file}>{status.current_file}</code>
          </div>
        )}

        <div className="bulk-progress__counts">
          <span>
            <strong className="bulk-progress__count--exported">{status?.exported ?? 0}</strong>
            <small>신규</small>
          </span>
          <span>
            <strong>{status?.skipped_existing ?? 0}</strong>
            <small>건너뜀</small>
          </span>
          <span>
            <strong>{status?.skipped_empty ?? 0}</strong>
            <small>본문없음</small>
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
              {status.failed.slice(0, 20).map((f, i) => (
                <li key={i}>
                  <code>{f.rel_path}</code> — {f.error.slice(0, 120)}
                </li>
              ))}
              {status.failed.length > 20 && <li>… (외 {status.failed.length - 20}건)</li>}
            </ul>
          </details>
        )}

        <div className="bulk-progress__footer">
          {isRunning ? (
            <small className="bulk-progress__hint">
              완료될 때까지 닫기 비활성화. 백엔드 작업은 별도 프로세스라 앱 닫아도 계속됩니다.
            </small>
          ) : (
            <button onClick={onClose}>닫기</button>
          )}
        </div>
      </div>
    </div>
  );
}
