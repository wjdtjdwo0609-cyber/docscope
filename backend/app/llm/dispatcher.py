"""Backend-agnostic LLM dispatcher.

Each LLM slot (structure / ocr / memo) picks `ollama` or `mlx`. The call sites
don't care which — they pass the slot name and the dispatcher routes.
"""

from typing import Optional

from ..db import get_setting
from . import mlx_client, ollama

DEFAULT_MLX_STRUCTURE = "mlx-community/gemma-4-27b-it-4bit"
DEFAULT_MLX_OCR = "mlx-community/Qwen2.5-VL-7B-Instruct-4bit"

# historical defaults — used for auto-migration when a user never changed the setting
LEGACY_MLX_STRUCTURE_DEFAULTS = {"mlx-community/gemma-3-27b-it-4bit"}
LEGACY_MLX_OCR_DEFAULTS: set[str] = set()
DEFAULT_OLLAMA_STRUCTURE = "gemma4:31b"
DEFAULT_OLLAMA_OCR = "qwen2.5vl:7b"


def resolve_backend(slot: str) -> tuple[str, str]:
    """Return (backend, model_ref) for slot in {'structure', 'ocr'}.

    backend is 'ollama' or 'mlx'. model_ref is the Ollama model tag or the
    MLX model path (HF repo or local).
    """
    if slot == "structure":
        backend = get_setting("structure_backend") or "ollama"
        if backend == "mlx":
            return "mlx", get_setting("structure_model_mlx") or DEFAULT_MLX_STRUCTURE
        return "ollama", get_setting("structure_model") or DEFAULT_OLLAMA_STRUCTURE
    if slot == "ocr":
        backend = get_setting("ocr_backend") or "ollama"
        if backend == "mlx":
            return "mlx", get_setting("ocr_model_mlx") or DEFAULT_MLX_OCR
        return "ollama", get_setting("ocr_model") or DEFAULT_OLLAMA_OCR
    raise ValueError(f"unknown slot: {slot}")


async def generate(
    slot: str,
    prompt: str,
    *,
    system: Optional[str] = None,
    images: Optional[list[bytes]] = None,
    format: Optional[str] = None,
    options: Optional[dict] = None,
) -> str:
    backend, model = resolve_backend(slot)
    if backend == "mlx":
        return await mlx_client.generate(
            model, prompt, system=system, images=images, format=format, options=options
        )
    return await ollama.generate(
        model, prompt, system=system, images=images, format=format, options=options
    )


async def generate_json(
    slot: str, prompt: str, *, system: Optional[str] = None, options: Optional[dict] = None
) -> dict:
    backend, model = resolve_backend(slot)
    if backend == "mlx":
        return await mlx_client.generate_json(model, prompt, system=system, options=options)
    return await ollama.generate_json(model, prompt, system=system, options=options)
