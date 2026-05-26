import type { api } from "../lib/api";

type VerifyResult = Awaited<ReturnType<typeof api.verifyOcr>>;

interface Props {
  open: boolean;
  busy: boolean;
  error: string | null;
  result: VerifyResult | null;
  onClose: () => void;
  onRerun: (full: boolean) => void;
}

function scoreClass(s?: number | null): string {
  if (s == null) return "ocr-verify__score--unknown";
  if (s >= 8) return "ocr-verify__score--good";
  if (s >= 6) return "ocr-verify__score--ok";
  return "ocr-verify__score--bad";
}

export function OcrVerifyModal({ open, busy, error, result, onClose, onRerun }: Props) {
  if (!open) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal ocr-verify" onClick={(e) => e.stopPropagation()}>
        <div className="ocr-verify__header">
          <h2>🔍 OCR 검증</h2>
          <button className="ocr-verify__close" onClick={onClose} aria-label="닫기">
            ✕
          </button>
        </div>

        {busy && <div className="ocr-verify__busy">qwen2.5vl로 이미지 재판독 중…</div>}
        {error && !busy && <div className="ocr-verify__error">{error}</div>}

        {result && !busy && (
          <>
            <div className="ocr-verify__summary">
              <div className="ocr-verify__summary-row">
                <span>대상 docx</span>
                <code>{result.docx_rel_path}</code>
              </div>
              <div className="ocr-verify__summary-row">
                <span>검사</span>
                <span>
                  {result.checked} / {result.total_images} 이미지
                  {result.summary.mean_score != null && (
                    <>
                      {" · "}
                      <strong className={scoreClass(result.summary.mean_score)}>
                        평균 {result.summary.mean_score} / 10
                      </strong>
                    </>
                  )}
                </span>
              </div>
              {result.summary.flagged_images.length > 0 && (
                <div className="ocr-verify__summary-row ocr-verify__flags">
                  <span>⚠ 재검토 권장</span>
                  <span>이미지 {result.summary.flagged_images.join(", ")}</span>
                </div>
              )}
            </div>

            <div className="ocr-verify__items">
              {result.results.map((r) => (
                <div key={r.image_index} className="ocr-verify__item">
                  <div className="ocr-verify__item-head">
                    <strong>이미지 {r.image_index}</strong>
                    {r.error ? (
                      <span className="ocr-verify__score--bad">에러</span>
                    ) : r.score != null ? (
                      <span className={scoreClass(r.score)}>
                        {r.score} / 10
                        {r.coverage ? ` · ${r.coverage}` : ""}
                      </span>
                    ) : (
                      <span className="ocr-verify__score--unknown">판정 불가</span>
                    )}
                  </div>
                  {r.error && <div className="ocr-verify__error">{r.error}</div>}
                  {r.issues && r.issues.length > 0 && (
                    <ul className="ocr-verify__issues">
                      {r.issues.map((i, k) => (
                        <li key={k}>{i}</li>
                      ))}
                    </ul>
                  )}
                  {r.missed_text && r.missed_text.trim() && (
                    <div className="ocr-verify__missed">
                      <span className="ocr-verify__missed-label">누락:</span>{" "}
                      {r.missed_text}
                    </div>
                  )}
                  {r.extracted_preview && (
                    <details className="ocr-verify__preview">
                      <summary>추출된 텍스트 미리보기</summary>
                      <pre>{r.extracted_preview}</pre>
                    </details>
                  )}
                </div>
              ))}
            </div>
          </>
        )}

        <div className="ocr-verify__footer">
          <button
            className="ocr-verify__btn-secondary"
            onClick={() => onRerun(false)}
            disabled={busy}
          >
            샘플 재검사 (5개)
          </button>
          <button
            className="ocr-verify__btn-secondary"
            onClick={() => onRerun(true)}
            disabled={busy}
          >
            전체 재검사
          </button>
          <button onClick={onClose}>닫기</button>
        </div>
      </div>
    </div>
  );
}
