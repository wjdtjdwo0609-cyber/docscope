from fastapi import HTTPException

from ..db import get_setting, init_db, set_setting
from ..llm import dispatcher as llm_dispatcher
from ..llm import mlx_client
from ..llm.ollama import list_models as ollama_list_models


def initialize_defaults() -> None:
    init_db()
    defaults = {
        "structure_backend": "ollama",
        "structure_model": "gemma4:31b",
        "structure_model_mlx": llm_dispatcher.DEFAULT_MLX_STRUCTURE,
        "ocr_backend": "ollama",
        "ocr_model": "qwen2.5vl:7b",
        "ocr_model_mlx": llm_dispatcher.DEFAULT_MLX_OCR,
    }
    for key, value in defaults.items():
        if not get_setting(key):
            set_setting(key, value)

    cur_mlx_struct = get_setting("structure_model_mlx")
    if cur_mlx_struct in llm_dispatcher.LEGACY_MLX_STRUCTURE_DEFAULTS:
        set_setting("structure_model_mlx", llm_dispatcher.DEFAULT_MLX_STRUCTURE)
    cur_mlx_ocr = get_setting("ocr_model_mlx")
    if cur_mlx_ocr in llm_dispatcher.LEGACY_MLX_OCR_DEFAULTS:
        set_setting("ocr_model_mlx", llm_dispatcher.DEFAULT_MLX_OCR)


def health() -> dict:
    return {"ok": True}


async def list_installed_models() -> dict:
    try:
        models = await ollama_list_models()
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Ollama unreachable: {e}")
    return {"models": [{"name": m["name"], "size": m.get("size")} for m in models]}


def get_settings() -> dict:
    keys = [
        "structure_backend",
        "structure_model",
        "structure_model_mlx",
        "ocr_backend",
        "ocr_model",
        "ocr_model_mlx",
        "current_workspace",
    ]
    return {k: get_setting(k) for k in keys}


def update_settings(values: dict) -> dict:
    for key, value in values.items():
        if value is not None:
            set_setting(key, value)
    return get_settings()


def mlx_status() -> dict:
    try:
        return {"ok": True, **mlx_client.loaded_models()}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def mlx_unload() -> dict:
    mlx_client.clear_caches()
    return {"ok": True}

