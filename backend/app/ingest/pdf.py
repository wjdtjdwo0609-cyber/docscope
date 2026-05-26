import hashlib
from pathlib import Path
from typing import Optional

import fitz

from ..llm.dispatcher import generate

CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "cache"
OCR_SYSTEM = "You are an OCR engine. Return only the exact text visible on the page, preserving line breaks. No commentary."


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


async def ingest_pdf(path: Path) -> tuple[str, str]:
    """Return (title, full_text). Text cached on disk keyed by file MD5."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = _file_md5(path)
    cache_path = CACHE_DIR / f"{digest}.txt"

    doc = fitz.open(path)
    title = doc.metadata.get("title") or path.stem

    if cache_path.exists():
        return title, cache_path.read_text(encoding="utf-8")

    pages_text: list[str] = []
    for page in doc:
        text = page.get_text("text").strip()
        if len(text) < 40:
            pix = page.get_pixmap(dpi=200)
            img_bytes = pix.tobytes("png")
            text = (await generate("ocr", "Transcribe this page.", system=OCR_SYSTEM, images=[img_bytes])).strip()
        pages_text.append(text)

    full_text = "\n\n".join(pages_text)
    cache_path.write_text(full_text, encoding="utf-8")
    return title, full_text
