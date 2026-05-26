from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile

from ....application import ai_service
from ..schemas import MemoAIBody, SuggestTagsBody

router = APIRouter()


@router.post("/ai/suggest-tags")
async def ai_suggest_tags(body: SuggestTagsBody) -> dict:
    return await ai_service.suggest_tags(
        body.content,
        existing_tags=body.existing_tags,
        workspace_tags=body.workspace_tags,
    )


@router.post("/memo/transcribe")
async def memo_transcribe(
    audio: UploadFile = File(...),
    language: Optional[str] = Form(None),
) -> dict:
    return await ai_service.transcribe_upload(audio, language=language)


@router.post("/ai/memo")
async def ai_memo(body: MemoAIBody) -> dict:
    return await ai_service.memo(body.action, body.content, prompt_value=body.prompt)

