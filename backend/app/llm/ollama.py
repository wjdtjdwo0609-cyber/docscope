import base64
import json
import os
from typing import Optional

import httpx

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
DEFAULT_TIMEOUT = httpx.Timeout(600.0, connect=10.0)


async def list_models() -> list[dict]:
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        r = await client.get(f"{OLLAMA_URL}/api/tags")
        r.raise_for_status()
        return r.json().get("models", [])


async def generate(
    model: str,
    prompt: str,
    *,
    system: Optional[str] = None,
    images: Optional[list[bytes]] = None,
    format: Optional[str] = None,
    options: Optional[dict] = None,
) -> str:
    payload: dict = {"model": model, "prompt": prompt, "stream": False}
    if system:
        payload["system"] = system
    if images:
        payload["images"] = [base64.b64encode(img).decode("ascii") for img in images]
    if format:
        payload["format"] = format
    if options:
        payload["options"] = options

    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        r = await client.post(f"{OLLAMA_URL}/api/generate", json=payload)
        r.raise_for_status()
        return r.json().get("response", "")


async def generate_json(
    model: str, prompt: str, *, system: Optional[str] = None, options: Optional[dict] = None
) -> dict:
    raw = await generate(model, prompt, system=system, format="json", options=options)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(raw[start : end + 1])
        raise
