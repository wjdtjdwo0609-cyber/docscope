"""MLX-backed text and vision generation.

Mirrors the surface of `ollama.py`: `generate(model, prompt, system, images, format, options)`
and `generate_json(...)`. Models load lazily and are cached in-process so
subsequent calls reuse the weights.
"""

from __future__ import annotations

import asyncio
import io
import json
import threading
from typing import Optional

_TEXT_CACHE: dict[str, tuple[object, object]] = {}
_VISION_CACHE: dict[str, tuple[object, object, object]] = {}
_CACHE_LOCK = threading.Lock()


def _load_text(model_path: str) -> tuple[object, object]:
    with _CACHE_LOCK:
        hit = _TEXT_CACHE.get(model_path)
        if hit is not None:
            return hit
    from mlx_lm import load  # noqa: WPS433

    model, tokenizer = load(model_path)
    with _CACHE_LOCK:
        _TEXT_CACHE[model_path] = (model, tokenizer)
    return model, tokenizer


def _sync_generate_text(
    model_path: str,
    prompt: str,
    *,
    system: Optional[str],
    max_tokens: int,
    temperature: float,
) -> str:
    from mlx_lm import generate  # noqa: WPS433

    model, tokenizer = _load_text(model_path)

    # apply chat template when available
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    if hasattr(tokenizer, "apply_chat_template"):
        formatted = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
    else:
        formatted = ((system + "\n\n") if system else "") + prompt

    kwargs = {"max_tokens": max_tokens}
    try:
        # newer mlx-lm passes sampler via make_sampler
        from mlx_lm.sample_utils import make_sampler  # noqa: WPS433

        kwargs["sampler"] = make_sampler(temp=temperature)
    except Exception:
        # older API accepts temp keyword
        kwargs["temp"] = temperature

    return generate(model, tokenizer, prompt=formatted, **kwargs)


async def generate(
    model: str,
    prompt: str,
    *,
    system: Optional[str] = None,
    images: Optional[list[bytes]] = None,
    format: Optional[str] = None,
    options: Optional[dict] = None,
) -> str:
    options = options or {}
    max_tokens = int(options.get("num_predict") or options.get("max_tokens") or 2048)
    temperature = float(options.get("temperature", 0.3))

    if images:
        return await _generate_vision(
            model,
            prompt,
            system=system,
            images=images,
            max_tokens=max_tokens,
            temperature=temperature,
        )
    return await asyncio.to_thread(
        _sync_generate_text,
        model,
        prompt,
        system=system,
        max_tokens=max_tokens,
        temperature=temperature,
    )


async def generate_json(
    model: str, prompt: str, *, system: Optional[str] = None, options: Optional[dict] = None
) -> dict:
    raw = await generate(model, prompt, system=system, options=options)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        s = raw.find("{")
        e = raw.rfind("}")
        if s != -1 and e != -1 and e > s:
            return json.loads(raw[s : e + 1])
        raise


# ---------- vision ----------


def _load_vision(model_path: str) -> tuple[object, object, object]:
    with _CACHE_LOCK:
        hit = _VISION_CACHE.get(model_path)
        if hit is not None:
            return hit
    from mlx_vlm import load as vload  # noqa: WPS433
    from mlx_vlm.utils import load_config  # noqa: WPS433

    model, processor = vload(model_path)
    config = load_config(model_path)
    with _CACHE_LOCK:
        _VISION_CACHE[model_path] = (model, processor, config)
    return model, processor, config


def _sync_generate_vision(
    model_path: str,
    prompt: str,
    *,
    system: Optional[str],
    images: list[bytes],
    max_tokens: int,
    temperature: float,
) -> str:
    from PIL import Image  # noqa: WPS433
    from mlx_vlm import generate as vgen  # noqa: WPS433
    from mlx_vlm.prompt_utils import apply_chat_template  # noqa: WPS433

    model, processor, config = _load_vision(model_path)

    pil_images = [Image.open(io.BytesIO(b)).convert("RGB") for b in images]
    effective_prompt = prompt if not system else (system + "\n\n" + prompt)
    formatted = apply_chat_template(processor, config, effective_prompt, num_images=len(pil_images))
    out = vgen(
        model,
        processor,
        formatted,
        image=pil_images if len(pil_images) > 1 else pil_images[0],
        max_tokens=max_tokens,
        temp=temperature,
        verbose=False,
    )
    return getattr(out, "text", str(out))


async def _generate_vision(
    model: str,
    prompt: str,
    *,
    system: Optional[str],
    images: list[bytes],
    max_tokens: int,
    temperature: float,
) -> str:
    return await asyncio.to_thread(
        _sync_generate_vision,
        model,
        prompt,
        system=system,
        images=images,
        max_tokens=max_tokens,
        temperature=temperature,
    )


def clear_caches() -> None:
    with _CACHE_LOCK:
        _TEXT_CACHE.clear()
        _VISION_CACHE.clear()


def loaded_models() -> dict:
    with _CACHE_LOCK:
        return {
            "text": list(_TEXT_CACHE.keys()),
            "vision": list(_VISION_CACHE.keys()),
        }
