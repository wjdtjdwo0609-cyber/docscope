import { useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { api } from "../lib/api";
import type { BacklinkRef, DocumentPayload, NodeLabel, NodeMemo } from "../lib/types";

interface Props {
  docPath: string | null;
  nodeId: string | null;
  nodeLabel: string | null;
  nodeMemo: NodeMemo | null;
  nodeLabels: NodeLabel[];
  onDocUpdated: (doc: DocumentPayload) => void;
  onJumpTo: (relPath: string, nodeId?: string) => void;
}

type Mode = "split" | "edit" | "preview";
type AIAction = "clean" | "expand" | "summarize" | "prompt";

interface AIResult {
  response: string;
  model: string;
  action: AIAction;
}

function currentWikilinkQuery(text: string, caret: number): {start: number; query: string} | null {
  const before = text.slice(0, caret);
  const lastOpen = before.lastIndexOf("[[");
  if (lastOpen < 0) return null;
  const after = before.slice(lastOpen + 2);
  if (after.includes("]]") || after.includes("\n")) return null;
  return { start: lastOpen, query: after };
}

export function MemoPanel({
  docPath,
  nodeId,
  nodeLabel,
  nodeMemo,
  nodeLabels,
  onDocUpdated,
  onJumpTo,
}: Props) {
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [mode, setMode] = useState<Mode>("split");
  const [aiBusy, setAiBusy] = useState<AIAction | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);
  const [aiResult, setAiResult] = useState<AIResult | null>(null);
  const [promptInput, setPromptInput] = useState("");
  const [caret, setCaret] = useState(0);
  const [acIdx, setAcIdx] = useState(0);
  const [backlinks, setBacklinks] = useState<BacklinkRef[]>([]);
  const [suggestions, setSuggestions] = useState<
    { rel_path: string; doc_title: string; node_id: string; label: string; preview: string; score: number }[]
  >([]);
  const [suggestBusy, setSuggestBusy] = useState(false);
  const [suggestError, setSuggestError] = useState<string | null>(null);
  const [suggestOpen, setSuggestOpen] = useState(false);
  const [tagSuggestions, setTagSuggestions] = useState<string[]>([]);
  const [tagBusy, setTagBusy] = useState(false);
  const [tagError, setTagError] = useState<string | null>(null);
  const [recState, setRecState] = useState<"idle" | "recording" | "transcribing">("idle");
  const [recError, setRecError] = useState<string | null>(null);
  const recRef = useRef<MediaRecorder | null>(null);
  const recChunksRef = useRef<Blob[]>([]);
  const editorRef = useRef<HTMLTextAreaElement | null>(null);
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastSavedRef = useRef<string>("");

  useEffect(() => {
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
    };
  }, [nodeId]);

  useEffect(() => {
    const next = nodeMemo?.content ?? "";
    setDraft(next);
    lastSavedRef.current = next;
  }, [nodeId, nodeMemo]);

  // reset suggestion panels when switching nodes
  useEffect(() => {
    setSuggestions([]);
    setSuggestError(null);
    setSuggestOpen(false);
    setTagSuggestions([]);
    setTagError(null);
  }, [nodeId, docPath]);

  // backlinks: who references this node's label?
  useEffect(() => {
    if (!nodeLabel) {
      setBacklinks([]);
      return;
    }
    let cancelled = false;
    api
      .getBacklinks(nodeLabel)
      .then((r) => {
        if (!cancelled) setBacklinks(r.references);
      })
      .catch(() => !cancelled && setBacklinks([]));
    return () => {
      cancelled = true;
    };
  }, [nodeLabel, nodeMemo?.updated_at]);

  const persist = (content: string) => {
    if (!docPath || !nodeId) return;
    if (content === lastSavedRef.current) return;
    lastSavedRef.current = content;
    setSaving(true);
    api
      .upsertNodeMemo(docPath, nodeId, content)
      .then(onDocUpdated)
      .catch((e) => console.error("memo save failed", e))
      .finally(() => setSaving(false));
  };

  const onChange = (v: string, nextCaret: number) => {
    setDraft(v);
    setCaret(nextCaret);
    setAcIdx(0);
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => persist(v), 500);
  };

  const flushNow = () => {
    if (saveTimer.current) {
      clearTimeout(saveTimer.current);
      saveTimer.current = null;
    }
    if (draft !== lastSavedRef.current) persist(draft);
  };

  const runAI = async (action: AIAction, prompt?: string) => {
    setAiBusy(action);
    setAiError(null);
    setAiResult(null);
    try {
      const r = await api.aiMemo({ action, content: draft, prompt });
      setAiResult({ response: r.response, model: r.model, action: r.action as AIAction });
    } catch (e: any) {
      setAiError(e.message ?? String(e));
    } finally {
      setAiBusy(null);
    }
  };

  const applyResponse = (mode: "replace" | "insert") => {
    if (!aiResult) return;
    const next = mode === "replace" ? aiResult.response : (draft.trim() ? draft + "\n\n" : "") + aiResult.response;
    setDraft(next);
    persist(next);
    setAiResult(null);
    setPromptInput("");
  };

  // ---- autocomplete ----
  const ac = useMemo(() => currentWikilinkQuery(draft, caret), [draft, caret]);
  const acSuggestions = useMemo(() => {
    if (!ac) return [];
    const q = ac.query.trim().toLowerCase();
    if (q.length === 0) return nodeLabels.slice(0, 8);
    return nodeLabels
      .filter((l) => l.label.toLowerCase().includes(q))
      .slice(0, 8);
  }, [ac, nodeLabels]);

  const completeWikilink = (label: string) => {
    if (!ac || !editorRef.current) return;
    const before = draft.slice(0, ac.start);
    const after = draft.slice(caret);
    const inserted = `[[${label}]]`;
    const next = before + inserted + after;
    setDraft(next);
    const newCaret = before.length + inserted.length;
    // persist immediately so backlinks refresh
    persist(next);
    requestAnimationFrame(() => {
      if (editorRef.current) {
        editorRef.current.focus();
        editorRef.current.setSelectionRange(newCaret, newCaret);
        setCaret(newCaret);
      }
    });
  };

  const onEditorKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (!ac || acSuggestions.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setAcIdx((i) => (i + 1) % acSuggestions.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setAcIdx((i) => (i - 1 + acSuggestions.length) % acSuggestions.length);
    } else if (e.key === "Enter" || e.key === "Tab") {
      e.preventDefault();
      completeWikilink(acSuggestions[acIdx].label);
    } else if (e.key === "Escape") {
      e.preventDefault();
      // cancel autocomplete by inserting a space (breaks the [[ pattern)
      // simpler: just close by moving caret
      setAcIdx(0);
    }
  };

  if (!nodeId || !docPath) {
    return (
      <div className="memo-panel memo-panel--empty">
        <p>노드를 클릭해 메모를 작성하세요.</p>
        <p className="hint">
          마크다운 + <code>[[링크]]</code> + <code>#태그</code> 지원. AI 도구로 확장·정리도 가능해요.
        </p>
      </div>
    );
  }

  const tags = nodeMemo?.tags ?? [];

  const loadSuggestions = async () => {
    if (!docPath || !nodeId) return;
    setSuggestBusy(true);
    setSuggestError(null);
    setSuggestOpen(true);
    try {
      const r = await api.suggestLinks(docPath, nodeId, 6);
      setSuggestions(r.suggestions);
    } catch (e: any) {
      setSuggestError(e?.message ?? String(e));
      setSuggestions([]);
    } finally {
      setSuggestBusy(false);
    }
  };

  const loadTagSuggestions = async () => {
    if (!docPath || !nodeId) return;
    const content = draft.trim();
    if (!content) {
      setTagError("메모가 비어 있어요. 내용을 먼저 작성하세요.");
      return;
    }
    setTagBusy(true);
    setTagError(null);
    try {
      // pull workspace-wide tag frequency so the LLM prefers reusing existing ones
      const ws = await api.getWorkspaceTags().catch(() => null);
      const wsTags = ws?.tags
        ?.slice()
        .sort((a, b) => b.count - a.count)
        .map((t) => t.tag) ?? [];
      const r = await api.aiSuggestTags({
        content,
        existing_tags: nodeMemo?.tags ?? [],
        workspace_tags: wsTags,
      });
      setTagSuggestions(r.tags);
      if (r.tags.length === 0) setTagError("제안 결과가 없어요.");
    } catch (e: any) {
      setTagError(e?.message ?? String(e));
      setTagSuggestions([]);
    } finally {
      setTagBusy(false);
    }
  };

  const applyTag = (tag: string) => {
    if (!tag) return;
    const clean = tag.replace(/^#+/, "").trim();
    if (!clean) return;
    if ((nodeMemo?.tags ?? []).some((t) => t.toLowerCase() === clean.toLowerCase())) return;
    const insert = `#${clean}`;
    const next = draft.trim() ? `${draft.replace(/\s+$/, "")} ${insert}` : insert;
    setDraft(next);
    persist(next);
    setTagSuggestions((prev) => prev.filter((t) => t.toLowerCase() !== clean.toLowerCase()));
  };

  const insertLinkFromSuggestion = (label: string) => {
    if (!label) return;
    const insert = `[[${label}]]`;
    const next = draft.trim() ? `${draft.replace(/\s+$/, "")} ${insert}` : insert;
    setDraft(next);
    persist(next);
    setSuggestions((prev) => prev.filter((s) => s.label !== label));
  };

  const insertTranscript = (text: string) => {
    if (!text.trim()) return;
    const ta = editorRef.current;
    const at = ta && document.activeElement === ta
      ? (ta.selectionStart ?? draft.length)
      : draft.length;
    const before = draft.slice(0, at);
    const after = draft.slice(at);
    const needsSpaceBefore = before && !/\s$/.test(before);
    const needsSpaceAfter = after && !/^\s/.test(after);
    const next =
      before + (needsSpaceBefore ? " " : "") + text.trim() + (needsSpaceAfter ? " " : "") + after;
    setDraft(next);
    persist(next);
    requestAnimationFrame(() => {
      if (ta) {
        ta.focus();
        const caretAt = before.length + (needsSpaceBefore ? 1 : 0) + text.trim().length;
        ta.setSelectionRange(caretAt, caretAt);
        setCaret(caretAt);
      }
    });
  };

  const stopRecording = () => {
    const rec = recRef.current;
    if (rec && rec.state !== "inactive") rec.stop();
  };

  const startRecording = async () => {
    if (recState !== "idle") {
      stopRecording();
      return;
    }
    setRecError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mime =
        MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : MediaRecorder.isTypeSupported("audio/mp4")
          ? "audio/mp4"
          : "";
      const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
      recRef.current = rec;
      recChunksRef.current = [];
      rec.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) recChunksRef.current.push(e.data);
      };
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const chunks = recChunksRef.current;
        recChunksRef.current = [];
        recRef.current = null;
        if (chunks.length === 0) {
          setRecState("idle");
          return;
        }
        const type = chunks[0].type || mime || "audio/webm";
        const ext = type.includes("mp4")
          ? "m4a"
          : type.includes("ogg")
          ? "ogg"
          : type.includes("wav")
          ? "wav"
          : "webm";
        const blob = new Blob(chunks, { type });
        setRecState("transcribing");
        try {
          const r = await api.transcribeAudio(blob, `memo.${ext}`);
          if (r.text) insertTranscript(r.text);
          else setRecError("인식된 음성이 없어요.");
        } catch (e: any) {
          setRecError(e?.message ?? String(e));
        } finally {
          setRecState("idle");
        }
      };
      rec.start();
      setRecState("recording");
    } catch (e: any) {
      setRecError(e?.message ?? String(e));
      setRecState("idle");
    }
  };

  const onRenameHeader = async () => {
    if (!docPath || !nodeId || !nodeLabel) return;
    const next = window.prompt(
      `노드 이름 바꾸기\n\n전 워크스페이스의 [[${nodeLabel}]] 링크도 자동 갱신됩니다.`,
      nodeLabel,
    );
    if (!next || next.trim() === nodeLabel) return;
    try {
      const r = await api.renameNode(docPath, nodeId, next.trim(), "tree");
      if (r.updated_refs > 0) {
        console.log(`renamed: ${r.old_label} → ${r.new_label}, ${r.updated_refs} link(s) updated`);
      }
      // reload doc to reflect the rename
      const fresh = await api.openDocument(docPath);
      onDocUpdated(fresh);
    } catch (e: any) {
      console.error("rename failed", e);
    }
  };

  return (
    <div className="memo-panel">
      <div className="memo-panel__header">
        <h3
          title={`${nodeLabel ?? ""}\n더블클릭: 이름 바꾸기 (wikilink 전역 갱신)`}
          onDoubleClick={onRenameHeader}
          style={{ cursor: "text" }}
        >
          {nodeLabel ?? "메모"}
        </h3>
        <span className="memo-panel__status">
          {saving ? "저장 중…" : draft.trim() ? "저장됨" : "비어있음"}
        </span>
      </div>
      {(tags.length > 0 || draft.trim()) && (
        <div className="memo-panel__tag-row">
          {tags.map((t) => (
            <span key={t} className="memo-tag">#{t}</span>
          ))}
          <button
            className="memo-tag-suggest-btn"
            onClick={loadTagSuggestions}
            disabled={tagBusy || !draft.trim()}
            title="메모 내용을 분석해서 태그 후보를 제안합니다"
          >
            {tagBusy ? "…" : "+ AI 태그"}
          </button>
          {tagSuggestions.map((t) => (
            <button
              key={`sg-${t}`}
              className="memo-tag memo-tag--suggest"
              onClick={() => applyTag(t)}
              title="클릭해서 메모에 추가"
            >
              #{t}
            </button>
          ))}
          {tagError && <span className="memo-tag-error">{tagError}</span>}
        </div>
      )}
      <div className="memo-panel__tabs" role="tablist">
        {(["split", "edit", "preview"] as const).map((m) => (
          <button
            key={m}
            role="tab"
            className={`memo-panel__tab ${mode === m ? "active" : ""}`}
            onClick={() => {
              if (mode !== "preview" && m === "preview") flushNow();
              setMode(m);
            }}
          >
            {m === "split" ? "분할" : m === "edit" ? "편집" : "미리보기"}
          </button>
        ))}
      </div>

      <div className={`memo-panel__body memo-panel__body--${mode}`}>
        {(mode === "edit" || mode === "split") && (
          <div className="memo-panel__editor-wrap">
            <textarea
              ref={editorRef}
              className="memo-panel__editor"
              value={draft}
              onChange={(e) => onChange(e.target.value, e.target.selectionStart ?? 0)}
              onKeyUp={(e) => setCaret(e.currentTarget.selectionStart ?? 0)}
              onClick={(e) => setCaret(e.currentTarget.selectionStart ?? 0)}
              onKeyDown={onEditorKeyDown}
              onBlur={flushNow}
              placeholder="# 제목
본문을 **마크다운** 으로 작성하세요.
[[노드 이름]] 으로 다른 노드 참조 · #태그 로 분류"
              spellCheck={false}
            />
            {ac && acSuggestions.length > 0 && (
              <div className="ac-popover" role="listbox">
                <div className="ac-popover__hint">[[ 자동완성</div>
                {acSuggestions.map((l, i) => (
                  <button
                    key={l.label}
                    role="option"
                    aria-selected={i === acIdx}
                    className={`ac-popover__item ${i === acIdx ? "active" : ""}`}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      completeWikilink(l.label);
                    }}
                    onMouseEnter={() => setAcIdx(i)}
                  >
                    <span className="ac-popover__label">{l.label}</span>
                    {l.rel_paths.length > 1 && (
                      <span className="ac-popover__count">{l.rel_paths.length}</span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {(mode === "preview" || mode === "split") && (
          <div className="memo-panel__preview markdown-body">
            {draft.trim() ? (
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{draft}</ReactMarkdown>
            ) : (
              <p className="memo-panel__preview-empty">미리보기가 여기에 나타납니다.</p>
            )}
          </div>
        )}
      </div>

      <div className="suggest-panel">
        <div className="suggest-panel__header">
          <button
            className="suggest-panel__toggle"
            onClick={suggestOpen && !suggestBusy ? () => setSuggestOpen(false) : loadSuggestions}
            disabled={suggestBusy}
            title="유사한 다른 문서의 노드를 임베딩으로 찾아줍니다"
          >
            {suggestBusy ? "찾는 중…" : suggestOpen ? "연결 제안 닫기" : "🔗 연결 제안"}
          </button>
          {suggestOpen && !suggestBusy && suggestions.length > 0 && (
            <span className="suggest-panel__count">{suggestions.length}개</span>
          )}
        </div>
        {suggestOpen && (
          <>
            {suggestError && <div className="suggest-panel__error">{suggestError}</div>}
            {!suggestBusy && !suggestError && suggestions.length === 0 && (
              <div className="suggest-panel__empty">
                관련 노드를 찾지 못했어요. 메모를 더 작성한 뒤 다시 시도해보세요.
              </div>
            )}
            {suggestions.length > 0 && (
              <ul className="suggest-panel__items">
                {suggestions.map((s) => (
                  <li key={`${s.rel_path}:${s.node_id}`} className="suggest-panel__item">
                    <button
                      className="suggest-panel__link"
                      onClick={() => insertLinkFromSuggestion(s.label)}
                      title="메모에 [[링크]] 로 삽입"
                    >
                      + [[{s.label}]]
                    </button>
                    <button
                      className="suggest-panel__open"
                      onClick={() => onJumpTo(s.rel_path, s.node_id)}
                      title={s.doc_title}
                    >
                      <span className="suggest-panel__doc">{s.doc_title}</span>
                      <span className="suggest-panel__score">{(s.score * 100).toFixed(0)}%</span>
                      {s.preview && (
                        <span className="suggest-panel__excerpt">
                          {s.preview.replace(/\n/g, " ").slice(0, 80)}
                          {s.preview.length > 80 ? "…" : ""}
                        </span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>

      {backlinks.length > 0 && (
        <div className="backlinks-panel">
          <div className="backlinks-panel__title">← 이 노드를 언급한 메모 ({backlinks.length})</div>
          <ul className="backlinks-panel__items">
            {backlinks.map((b) => (
              <li key={`${b.rel_path}:${b.node_id}`}>
                <button
                  className="backlinks-panel__item"
                  onClick={() => onJumpTo(b.rel_path, b.node_id)}
                  title={b.doc_title}
                >
                  <span className="backlinks-panel__doc">{b.doc_title}</span>
                  <span className="backlinks-panel__sep">›</span>
                  <span className="backlinks-panel__node">{b.node_label || "(이름 없음)"}</span>
                  {b.memo_excerpt && (
                    <span className="backlinks-panel__excerpt">
                      {b.memo_excerpt.replace(/\n/g, " ").slice(0, 80)}
                      {b.memo_excerpt.length > 80 ? "…" : ""}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="memo-ai">
        <div className="memo-ai__actions">
          <button
            className={`memo-ai__btn memo-ai__mic memo-ai__mic--${recState}`}
            onClick={startRecording}
            disabled={recState === "transcribing"}
            title={
              recState === "recording"
                ? "클릭해서 녹음 종료 + 받아쓰기"
                : recState === "transcribing"
                ? "받아쓰는 중… (로컬 mlx-whisper)"
                : "음성으로 메모 추가 (로컬 transcription)"
            }
          >
            {recState === "recording" ? "■" : recState === "transcribing" ? "…" : "🎙"}
          </button>
          {(
            [
              ["clean", "정리"],
              ["expand", "확장"],
              ["summarize", "요약"],
            ] as const
          ).map(([action, label]) => (
            <button
              key={action}
              className="memo-ai__btn"
              onClick={() => runAI(action)}
              disabled={aiBusy !== null || !draft.trim()}
              title={
                action === "clean"
                  ? "포맷·구조 다듬기"
                  : action === "expand"
                  ? "관련 세부내용·예시로 확장"
                  : "핵심만 요약"
              }
            >
              {aiBusy === action ? "…" : label}
            </button>
          ))}
        </div>
        <form
          className="memo-ai__prompt"
          onSubmit={(e) => {
            e.preventDefault();
            if (!promptInput.trim() || aiBusy) return;
            runAI("prompt", promptInput.trim());
          }}
        >
          <input
            type="text"
            placeholder="AI에게 요청… (예: 'React Flow 개념 설명')"
            value={promptInput}
            onChange={(e) => setPromptInput(e.target.value)}
            disabled={aiBusy !== null}
          />
          <button
            type="submit"
            disabled={!promptInput.trim() || aiBusy !== null}
            aria-label="AI에게 요청"
            title="요청"
          >
            {aiBusy === "prompt" ? "…" : "↑"}
          </button>
        </form>
        {aiError && <div className="memo-ai__error">{aiError}</div>}
        {recError && <div className="memo-ai__error">{recError}</div>}
      </div>

      {aiResult && (
        <AIResultModal
          result={aiResult}
          onCancel={() => setAiResult(null)}
          onInsert={() => applyResponse("insert")}
          onReplace={() => applyResponse("replace")}
        />
      )}
    </div>
  );
}

function AIResultModal({
  result,
  onCancel,
  onInsert,
  onReplace,
}: {
  result: AIResult;
  onCancel: () => void;
  onInsert: () => void;
  onReplace: () => void;
}) {
  return (
    <div className="modal-overlay" onClick={onCancel}>
      <div className="modal ai-modal" onClick={(e) => e.stopPropagation()}>
        <div className="ai-modal__header">
          <h2>AI 응답</h2>
          <span className="ai-modal__meta">
            {result.action === "clean"
              ? "정리"
              : result.action === "expand"
              ? "확장"
              : result.action === "summarize"
              ? "요약"
              : "프롬프트"}{" "}
            · {result.model}
          </span>
        </div>
        <div className="ai-modal__body markdown-body">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{result.response}</ReactMarkdown>
        </div>
        <div className="modal__footer">
          <button className="ai-modal__btn-secondary" onClick={onCancel}>취소</button>
          <button className="ai-modal__btn-secondary" onClick={onInsert}>추가 삽입</button>
          <button onClick={onReplace}>전체 교체</button>
        </div>
      </div>
    </div>
  );
}
