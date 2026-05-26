"""Image-only DOCX fallback.

Some DOCX files (Samsung Notes backups, scanned notes, handwritten notebooks)
contain only embedded images and zero `<w:t>` runs — python-docx returns an
empty string. For those files we pull the PNG/JPEG assets out of the zip and
run them through the VL OCR model (qwen2.5vl by default).

Returned shape matches the other `ingest_*` functions: (title, full_text, outline).
`outline` is empty since OCR output has no reliable structure.

Safeguards:
- 180s hard timeout per image (asyncio.wait_for) — a stuck Ollama call cannot
  hang the conversion forever.
- MAX_IMAGES_PER_FILE caps per-file work; files with more images are stubbed
  out with a marker so the user can handle them manually.
- Each image is downscaled to MAX_IMAGE_PX on its longest side before being
  sent to the model. A 3.5MB scan resizes to <500KB, which the model accepts
  far more reliably and processes 3-5x faster.
"""

import asyncio
import io
import sys
import zipfile
from pathlib import Path

from PIL import Image

from ..llm.dispatcher import generate as llm_generate
from ..state import BULK_STATUS

OCR_TIMEOUT_S = 180.0
MAX_IMAGES_PER_FILE = 60       # files with more than this are stubbed out
MAX_IMAGE_PX = 1600            # longest-side cap for OCR input
MAX_IMAGE_BYTES_RAW = 6 * 1024 * 1024  # only resize if larger than this

_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")

_OCR_SYSTEM = (
    "You are an OCR engine. The user shows you one image at a time. "
    "Extract ALL visible text verbatim. Preserve line breaks and bullet structure. "
    "Do NOT add commentary, do NOT wrap in code fences. If the image has no text, reply with an empty line."
)

_OCR_USER = "Extract every piece of text from this image. Return only the text."


def _extract_images(path: Path) -> list[tuple[str, bytes]]:
    """Return (name, bytes) for each image in `word/media/` of the docx zip."""
    out: list[tuple[str, bytes]] = []
    with zipfile.ZipFile(path) as zf:
        for name in sorted(zf.namelist()):
            if not name.lower().startswith("word/media/"):
                continue
            if not name.lower().endswith(_IMAGE_EXTS):
                continue
            try:
                out.append((name.split("/")[-1], zf.read(name)))
            except Exception:
                continue
    return out


def _shrink_image(blob: bytes, max_px: int = MAX_IMAGE_PX) -> bytes:
    """Resize an image so its longest side is at most max_px. Returns JPEG bytes
    (smaller + universally accepted) on success; original bytes on failure.
    """
    if len(blob) <= MAX_IMAGE_BYTES_RAW:
        # quick path: small enough, but check pixels too
        try:
            with Image.open(io.BytesIO(blob)) as im:
                w, h = im.size
                if max(w, h) <= max_px:
                    return blob
        except Exception:
            return blob
    try:
        with Image.open(io.BytesIO(blob)) as im:
            im = im.convert("RGB")
            w, h = im.size
            scale = max_px / max(w, h)
            if scale < 1.0:
                im = im.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=85, optimize=True)
            return buf.getvalue()
    except Exception:
        return blob


async def ocr_docx(path: Path) -> tuple[str, str, list[dict]]:
    """OCR every embedded image, stitch results into markdown."""
    title = path.stem
    images = _extract_images(path)
    if not images:
        return title, "", []

    total = len(images)

    # too many images → bail out with a stub instead of locking the system for hours
    if total > MAX_IMAGES_PER_FILE:
        print(
            f"[ocr_docx] {path.name}: {total} images exceed cap {MAX_IMAGES_PER_FILE}, stubbing",
            file=sys.stderr, flush=True,
        )
        stub = (
            f"# {title}\n\n"
            f"_(이 문서는 이미지 {total}장으로 자동 OCR 한도({MAX_IMAGES_PER_FILE}장)를 초과합니다.)_\n\n"
            f"_(개별 변환을 원하면 단일 문서 클릭으로 수동 처리하거나, 한도를 올려서 다시 실행해주세요.)_\n"
        )
        return title, stub, []

    sections: list[str] = [f"# {title}", ""]
    BULK_STATUS["current_image_total"] = total
    for idx, (_name, blob) in enumerate(images, start=1):
        BULK_STATUS["current_image"] = idx
        original_kb = len(blob) // 1024
        blob = _shrink_image(blob)
        shrunk_kb = len(blob) // 1024
        print(
            f"[ocr_docx] {path.name}: image {idx}/{total} ({original_kb}KB → {shrunk_kb}KB)",
            file=sys.stderr, flush=True,
        )
        try:
            text = await asyncio.wait_for(
                llm_generate(
                    "ocr",
                    _OCR_USER,
                    system=_OCR_SYSTEM,
                    images=[blob],
                    options={"temperature": 0.0},
                ),
                timeout=OCR_TIMEOUT_S,
            )
        except asyncio.TimeoutError:
            print(f"[ocr_docx]   image {idx} TIMEOUT after {OCR_TIMEOUT_S:.0f}s", file=sys.stderr, flush=True)
            sections.append(f"## 이미지 {idx}")
            sections.append(f"_(OCR 타임아웃 — {OCR_TIMEOUT_S:.0f}초 초과)_")
            sections.append("")
            continue
        except Exception as e:
            print(f"[ocr_docx]   image {idx} FAILED: {e}", file=sys.stderr, flush=True)
            sections.append(f"## 이미지 {idx}")
            sections.append(f"_(OCR 실패: {e})_")
            sections.append("")
            continue
        text = (text or "").strip()
        if not text:
            print(f"[ocr_docx]   image {idx} empty", file=sys.stderr, flush=True)
            continue
        sections.append(f"## 이미지 {idx}")
        sections.append(text)
        sections.append("")
    print(f"[ocr_docx] {path.name} done", file=sys.stderr, flush=True)

    full_text = "\n".join(sections).strip()
    return title, full_text, []
