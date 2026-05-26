"""Local audio transcription via mlx-whisper (Apple Silicon, no network).

Defaults to `whisper-small` (~250MB) — decent accuracy for Korean/English
memos without being slow. Model is pulled on first use and cached by HF.
"""

import asyncio
from pathlib import Path
from typing import Optional

DEFAULT_MODEL = "mlx-community/whisper-small-mlx"


def _sync_transcribe(audio_path: str, model: str, language: Optional[str]) -> dict:
    # imported lazily so the backend can start even if mlx-whisper isn't installed
    import mlx_whisper

    kwargs: dict = {"path_or_hf_repo": model, "verbose": False}
    if language:
        kwargs["language"] = language
    return mlx_whisper.transcribe(audio_path, **kwargs)


async def transcribe_file(
    audio_path: Path,
    *,
    model: str = DEFAULT_MODEL,
    language: Optional[str] = None,
) -> dict:
    """Run transcription on a thread so the event loop stays responsive."""
    result = await asyncio.to_thread(_sync_transcribe, str(audio_path), model, language)
    text = (result.get("text") or "").strip()
    detected_lang = result.get("language")
    return {"text": text, "language": detected_lang, "model": model}
