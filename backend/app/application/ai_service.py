from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile

from ..ingest.transcribe import transcribe_file
from ..llm import dispatcher as llm_dispatcher
from ..llm.dispatcher import generate as llm_generate

MEMO_SYSTEM = (
    "You help a user write clean, well-formatted Markdown notes. "
    "Output ONLY Markdown that can be pasted back into a note — no prose wrappers, "
    "no code-fence around the whole answer, no 'Here is…' preamble. "
    "Respond in the same language as the user's input."
)

TAG_SUGGEST_SYSTEM = (
    "You suggest concise, useful hashtag-style tags for a markdown note. "
    "Return ONLY compact JSON of the form {\"tags\": [\"foo\", \"bar-baz\"]}. "
    "Tags must be short (1-3 words, lowercased-kebab if multi-word), language of the note's dominant language, "
    "no leading '#', no spaces, no punctuation other than hyphen. "
    "Prefer reusing tags that already exist in the workspace. Skip overly generic tags like 'note' or 'todo'. "
    "Return 3 to 6 tags."
)


def memo_user_prompt(action: str, content: str, prompt: Optional[str]) -> str:
    if action == "clean":
        return (
            "다음 메모의 내용은 그대로 유지하되, 읽기 좋게 포맷과 구조만 다듬어줘. "
            "헤딩 계층, 리스트, 강조를 정리해.\n\n"
            f"---\n{content}\n---"
        )
    if action == "expand":
        return (
            "다음 메모의 기존 내용은 전부 유지하고, 관련된 맥락·예시·세부사항을 더해서 풍부하게 확장해줘.\n\n"
            f"---\n{content}\n---"
        )
    if action == "summarize":
        return (
            "다음 메모의 핵심을 간결하게 불릿 리스트로 요약해. 원본은 남기지 말고 요약만 반환.\n\n"
            f"---\n{content}\n---"
        )
    if action == "prompt":
        return (
            "현재 메모 내용:\n\n"
            f"---\n{content or '(비어있음)'}\n---\n\n"
            f"사용자 요청: {prompt or ''}\n\n"
            "요청을 만족하는 마크다운을 반환해. 요청에 명시적으로 '교체'가 없으면 메모에 덧붙일 수 있는 형태로만 내놔."
        )
    raise ValueError(f"unknown action: {action}")


def tag_suggest_prompt(content: str, existing: list[str], workspace: list[str]) -> str:
    parts = [
        "다음 메모를 위한 태그 후보를 제안해줘.",
        f"\n[메모]\n---\n{content.strip() or '(비어있음)'}\n---",
    ]
    if existing:
        parts.append(f"\n[이미 붙어있는 태그 (제외)]\n{', '.join('#' + t for t in existing)}")
    if workspace:
        top = workspace[:30]
        parts.append(
            f"\n[워크스페이스에서 자주 쓰인 태그 — 가능하면 재사용]\n{', '.join('#' + t for t in top)}"
        )
    parts.append("\n예시 응답: {\"tags\": [\"graph-theory\", \"obsidian\", \"pkm\"]}")
    return "\n".join(parts)


async def suggest_tags(
    content: str,
    existing_tags: Optional[list[str]] = None,
    workspace_tags: Optional[list[str]] = None,
) -> dict:
    backend, model = llm_dispatcher.resolve_backend("structure")
    existing = [t.strip().lstrip("#") for t in (existing_tags or []) if t.strip()]
    workspace = [t.strip().lstrip("#") for t in (workspace_tags or []) if t.strip()]
    prompt = tag_suggest_prompt(content or "", existing, workspace)
    try:
        raw = await llm_generate(
            "structure",
            prompt,
            system=TAG_SUGGEST_SYSTEM,
            format="json",
            options={"temperature": 0.2},
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"LLM call failed: {e}")

    import json as json_module
    tags: list[str] = []
    try:
        parsed = json_module.loads(raw)
        if isinstance(parsed, dict):
            maybe = parsed.get("tags")
            if isinstance(maybe, list):
                tags = [str(t) for t in maybe]
    except Exception:
        import re

        match = re.search(r"\[(.*?)\]", raw, re.S)
        if match:
            tags = [t.strip().strip('"\'') for t in match.group(1).split(",") if t.strip()]

    cleaned: list[str] = []
    existing_set = {t.lower() for t in existing}
    for tag in tags:
        tag = tag.strip().lstrip("#").strip()
        tag = "".join(ch for ch in tag.lower().replace(" ", "-") if ch.isalnum() or ch in "-_")
        if not tag or tag in existing_set:
            continue
        if tag not in cleaned:
            cleaned.append(tag)
    return {"tags": cleaned[:6], "model": f"{backend}:{model}"}


async def transcribe_upload(audio: UploadFile, language: Optional[str] = None) -> dict:
    import tempfile

    data = await audio.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty audio payload")

    suffix = ""
    if audio.filename and "." in audio.filename:
        suffix = "." + audio.filename.rsplit(".", 1)[-1].lower()
    elif audio.content_type:
        content_type = audio.content_type.lower()
        if "webm" in content_type:
            suffix = ".webm"
        elif "ogg" in content_type:
            suffix = ".ogg"
        elif "wav" in content_type:
            suffix = ".wav"
        elif "mp4" in content_type or "m4a" in content_type:
            suffix = ".m4a"
    if not suffix:
        suffix = ".webm"

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(data)
        tmp.flush()
        tmp.close()
        try:
            return await transcribe_file(Path(tmp.name), language=language)
        except ModuleNotFoundError as e:
            raise HTTPException(status_code=503, detail=f"mlx-whisper not installed: {e}")
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"transcription failed: {e}")
    finally:
        try:
            Path(tmp.name).unlink()
        except Exception:
            pass


async def memo(action: str, content: str, prompt_value: Optional[str] = None) -> dict:
    backend, model = llm_dispatcher.resolve_backend("structure")
    try:
        prompt = memo_user_prompt(action, content, prompt_value)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    try:
        response = await llm_generate(
            "structure", prompt, system=MEMO_SYSTEM, options={"temperature": 0.3}
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"LLM call failed: {e}")
    return {"response": response.strip(), "model": f"{backend}:{model}", "action": action}

