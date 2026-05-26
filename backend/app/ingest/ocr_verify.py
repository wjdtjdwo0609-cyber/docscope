"""OCR verification: for each image in an image-only DOCX, ask the VL model to
re-read the image AND judge whether the saved `.md` section captured it
correctly. Produces per-image verdicts (score 0-10, list of issues).

Works off the `.md` that `ocr_docx` wrote — the `## 이미지 N` section markers
are used to split the saved transcription back into per-image chunks.
"""

import asyncio
import json
import re
import sys
from pathlib import Path

from ..llm.dispatcher import generate as llm_generate
from .docx_ocr import OCR_TIMEOUT_S, _extract_images

_SECTION_RE = re.compile(r"^##\s*이미지\s*(\d+)\s*$", re.MULTILINE)

_REVIEW_SYSTEM = (
    "You are a meticulous OCR quality reviewer. The user shows you one image "
    "together with the text someone previously extracted from it. "
    "Judge how faithful that extraction is. Respond with STRICT JSON only, "
    "no prose, matching exactly this shape: "
    '{"score":0-10,"coverage":"complete|partial|missing","issues":["…","…"],"missed_text":"…"}. '
    "\"score\" 10 = perfect, 7 = minor issues, 4 = major omissions, 0 = nothing captured. "
    "Keep \"issues\" short (3 items max). \"missed_text\" contains important text from the "
    "image that is absent from the extraction (empty string if none). Respond in the same "
    "language as the image."
)

_REVIEW_USER_TEMPLATE = (
    "Image attached. Previously extracted text:\n"
    "---\n{extracted}\n---\n\n"
    "Review the extraction against the image. Return the JSON now."
)


def _parse_sections(md_text: str) -> list[str]:
    """Split the saved .md into per-image OCR chunks using the `## 이미지 N` markers.

    Returns a list whose index i corresponds to image (i+1). Missing sections
    (e.g. image had no text) are filled with empty strings.
    """
    # find all section boundaries
    out: dict[int, str] = {}
    matches = list(_SECTION_RE.finditer(md_text))
    for i, m in enumerate(matches):
        idx = int(m.group(1))
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(md_text)
        out[idx] = md_text[start:end].strip()
    if not out:
        return []
    n = max(out.keys())
    return [out.get(i + 1, "") for i in range(n)]


def locate_source_docx(workspace: Path, rel_path: str) -> Path | None:
    """Given a rel_path to an OCR-derived .md, find the sibling .docx source."""
    p = workspace / rel_path
    if p.suffix.lower() == ".docx":
        return p if p.exists() else None
    # try replacing .md with .docx
    candidate = p.with_suffix(".docx")
    return candidate if candidate.exists() else None


async def verify_docx_ocr(
    docx_path: Path,
    md_text: str,
    *,
    sample_size: int | None = None,
) -> dict:
    """Re-read each (or a sample of) image in the docx and judge the saved OCR.

    If `sample_size` is None → verify every image. Otherwise pick evenly-spaced
    indices so the sample is representative of start/middle/end.
    """
    images = _extract_images(docx_path)
    if not images:
        return {"total_images": 0, "checked": 0, "results": [], "summary": {}}

    sections = _parse_sections(md_text)

    # pick indices to check
    total = len(images)
    if sample_size is None or sample_size >= total:
        indices = list(range(total))
    else:
        sample_size = max(1, sample_size)
        step = max(1, total // sample_size)
        indices = list(range(0, total, step))[:sample_size]

    results: list[dict] = []
    for i in indices:
        _name, blob = images[i]
        extracted = sections[i] if i < len(sections) else ""
        prompt = _REVIEW_USER_TEMPLATE.format(extracted=extracted or "(아무 텍스트도 추출되지 않음)")
        print(f"[ocr_verify] {docx_path.name}: image {i+1}/{total}", file=sys.stderr, flush=True)
        try:
            raw = await asyncio.wait_for(
                llm_generate(
                    "ocr",
                    prompt,
                    system=_REVIEW_SYSTEM,
                    images=[blob],
                    format="json",
                    options={"temperature": 0.0},
                ),
                timeout=OCR_TIMEOUT_S,
            )
        except asyncio.TimeoutError:
            print(f"[ocr_verify]   image {i+1} TIMEOUT", file=sys.stderr, flush=True)
            results.append({"image_index": i + 1, "error": f"timeout after {OCR_TIMEOUT_S:.0f}s"})
            continue
        except Exception as e:
            print(f"[ocr_verify]   image {i+1} FAILED: {e}", file=sys.stderr, flush=True)
            results.append({
                "image_index": i + 1,
                "error": str(e),
            })
            continue

        verdict = _safe_parse_json(raw)
        verdict["image_index"] = i + 1
        verdict["extracted_preview"] = (extracted or "")[:240]
        results.append(verdict)

    # summary: mean score, distribution, any image with score<6 flagged
    numeric = [r.get("score") for r in results if isinstance(r.get("score"), (int, float))]
    mean = round(sum(numeric) / len(numeric), 2) if numeric else None
    flagged = [
        r["image_index"] for r in results
        if isinstance(r.get("score"), (int, float)) and r["score"] < 6
    ]
    summary = {
        "mean_score": mean,
        "checked": len(results),
        "total_images": total,
        "flagged_images": flagged,
        "errors": sum(1 for r in results if "error" in r),
    }
    return {
        "total_images": total,
        "checked": len(results),
        "results": results,
        "summary": summary,
    }


def _safe_parse_json(raw: str) -> dict:
    """Tolerant JSON parser for LLM output."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # try extracting the first {...} block
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(raw[start : end + 1])
        except json.JSONDecodeError:
            pass
    return {"score": None, "coverage": None, "issues": [f"unparsable model output: {raw[:100]}"]}
