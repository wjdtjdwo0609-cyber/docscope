"""URL → markdown file in workspace root.

Fetches the page with trafilatura, extracts main content as markdown-like
text with preserved headings, writes it as `<slug>.md` at the workspace
root, and returns the new rel_path so the caller can ingest it through
the normal markdown path.
"""

import re
from pathlib import Path
from typing import Optional

import trafilatura


def _slug(title: str) -> str:
    # keep unicode letters/digits (so Korean slugs stay readable); replace separators with dashes
    s = re.sub(r"[\\/:*?\"<>|]+", "", title)
    s = re.sub(r"\s+", "-", s.strip())
    s = s.strip("-")
    return s[:80] or "url-doc"


def import_url(url: str, workspace: Path) -> tuple[str, str, str]:
    """Fetch URL, extract markdown, save to workspace root.

    Returns (rel_path, title, saved_absolute_path)."""
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        raise ValueError(f"fetch failed: {url}")

    md = trafilatura.extract(
        downloaded,
        output_format="markdown",
        include_comments=False,
        include_tables=True,
        favor_recall=True,
    )
    if not md:
        raise ValueError(f"no extractable content at {url}")

    meta = trafilatura.extract_metadata(downloaded)
    title: Optional[str] = None
    author: Optional[str] = None
    if meta:
        title = (getattr(meta, "title", None) or "").strip() or None
        author = (getattr(meta, "author", None) or "").strip() or None
    title = title or url

    header = [f"# {title}", ""]
    if author:
        header.append(f"_By {author}_")
    header.append(f"_Source: <{url}>_")
    header.append("")
    full_md = "\n".join(header) + md

    stem = _slug(title)
    rel = f"{stem}.md"
    dest = workspace / rel
    # avoid clobbering: if same-name file exists, suffix with numbers
    n = 2
    while dest.exists():
        rel = f"{stem}-{n}.md"
        dest = workspace / rel
        n += 1

    dest.write_text(full_md, encoding="utf-8")
    return rel, title, str(dest)
