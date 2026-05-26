import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { LlmBackend, OllamaModel, Settings } from "../lib/types";

interface Props {
  open: boolean;
  onClose: () => void;
}

export function SettingsDialog({ open, onClose }: Props) {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [models, setModels] = useState<OllamaModel[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [mlxStatus, setMlxStatus] = useState<{ text: string[]; vision: string[] } | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    Promise.all([
      api.getSettings(),
      api.listModels().catch(() => ({ models: [] })),
      api.mlxStatus().catch(() => null),
    ])
      .then(([s, m, mlx]) => {
        setSettings(s);
        setModels(m.models);
        if (mlx && mlx.ok) setMlxStatus({ text: mlx.text ?? [], vision: mlx.vision ?? [] });
      })
      .catch((e) => setError(e.message ?? String(e)));
  }, [open]);

  if (!open) return null;

  const save = async (patch: Partial<Settings>) => {
    setSaving(true);
    try {
      const next = await api.updateSettings(patch);
      setSettings(next);
    } catch (e: any) {
      setError(e.message ?? String(e));
    } finally {
      setSaving(false);
    }
  };

  const unloadMlx = async () => {
    try {
      await api.mlxUnload();
      setMlxStatus({ text: [], vision: [] });
    } catch (e: any) {
      setError(e.message ?? String(e));
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal settings-modal" onClick={(e) => e.stopPropagation()}>
        <h2>설정</h2>
        {error && <div className="error-box">{error}</div>}
        {!settings ? (
          <p>불러오는 중…</p>
        ) : (
          <>
            <BackendSlot
              label="구조 추출"
              backend={settings.structure_backend}
              ollamaModel={settings.structure_model}
              mlxModel={settings.structure_model_mlx}
              ollamaModels={models}
              saving={saving}
              onBackend={(b) => save({ structure_backend: b })}
              onOllama={(v) => save({ structure_model: v })}
              onMlx={(v) => save({ structure_model_mlx: v })}
            />
            <BackendSlot
              label="PDF OCR"
              backend={settings.ocr_backend}
              ollamaModel={settings.ocr_model}
              mlxModel={settings.ocr_model_mlx}
              ollamaModels={models}
              saving={saving}
              onBackend={(b) => save({ ocr_backend: b })}
              onOllama={(v) => save({ ocr_model: v })}
              onMlx={(v) => save({ ocr_model_mlx: v })}
            />

            <div className="mlx-status">
              <div className="mlx-status__row">
                <span className="mlx-status__label">MLX 로드 상태</span>
                <div className="mlx-status__chips">
                  {mlxStatus && (mlxStatus.text.length + mlxStatus.vision.length) === 0 && (
                    <span className="chip chip--muted">비어있음</span>
                  )}
                  {mlxStatus?.text.map((m) => (
                    <span key={`t-${m}`} className="chip">📝 {m.split("/").slice(-1)[0]}</span>
                  ))}
                  {mlxStatus?.vision.map((m) => (
                    <span key={`v-${m}`} className="chip">👁 {m.split("/").slice(-1)[0]}</span>
                  ))}
                </div>
                {mlxStatus && (mlxStatus.text.length + mlxStatus.vision.length) > 0 && (
                  <button className="ai-modal__btn-secondary chip-btn" onClick={unloadMlx}>
                    언로드
                  </button>
                )}
              </div>
            </div>

            <p className="hint">
              <strong>Ollama</strong>는 HTTP API(<code>localhost:11434</code>) 기반, 이미 설치된 모델만 노출됩니다.{" "}
              <strong>MLX</strong>는 HuggingFace 경로를 입력하면 첫 호출에 다운로드·로드되고 이후 메모리에 상주합니다.
            </p>
          </>
        )}
        <div className="modal__footer">
          <button onClick={onClose}>닫기</button>
        </div>
      </div>
    </div>
  );
}

interface SlotProps {
  label: string;
  backend: LlmBackend;
  ollamaModel: string;
  mlxModel: string;
  ollamaModels: OllamaModel[];
  saving: boolean;
  onBackend: (b: LlmBackend) => void;
  onOllama: (v: string) => void;
  onMlx: (v: string) => void;
}

function BackendSlot({
  label,
  backend,
  ollamaModel,
  mlxModel,
  ollamaModels,
  saving,
  onBackend,
  onOllama,
  onMlx,
}: SlotProps) {
  return (
    <div className="slot-card">
      <div className="slot-card__header">
        <span className="slot-card__label">{label}</span>
        <div className="kind-tabs">
          {(["ollama", "mlx"] as LlmBackend[]).map((b) => (
            <button
              key={b}
              className={`kind-tab ${backend === b ? "active" : ""}`}
              onClick={() => onBackend(b)}
              disabled={saving}
            >
              {b === "ollama" ? "Ollama" : "MLX"}
            </button>
          ))}
        </div>
      </div>
      {backend === "ollama" ? (
        <select
          className="slot-card__select"
          value={ollamaModel}
          onChange={(e) => onOllama(e.target.value)}
          disabled={saving}
        >
          {ollamaModels.map((m) => (
            <option key={m.name} value={m.name}>
              {m.name} {m.size ? `(${(m.size / 1e9).toFixed(1)} GB)` : ""}
            </option>
          ))}
          {!ollamaModels.some((m) => m.name === ollamaModel) && (
            <option value={ollamaModel}>{ollamaModel}</option>
          )}
        </select>
      ) : (
        <input
          type="text"
          className="slot-card__input"
          value={mlxModel}
          onChange={(e) => onMlx(e.target.value)}
          onBlur={(e) => onMlx(e.target.value.trim())}
          placeholder="mlx-community/..."
          spellCheck={false}
          disabled={saving}
        />
      )}
    </div>
  );
}
