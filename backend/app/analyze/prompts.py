TREE_SYSTEM = (
    "You extract hierarchical structure from documents. "
    "Output ONLY valid JSON matching the schema the user requests. "
    "Keep titles concise (max 8 words). Keep summaries to one sentence."
)

TREE_USER_TEMPLATE = """Analyze the following document and extract its hierarchical structure.
Return JSON only, no prose:

{{
  "title": "...",
  "summary": "one short sentence",
  "children": [
    {{"title": "...", "summary": "...", "children": [...]}}
  ]
}}

Rules:
- Maximum 3 levels deep.
- At most 7 children per node.
- Cover the whole document, not just the start.
- Language: respond in the same language as the document.

DOCUMENT:
{text}
"""


def build_tree_prompt(text: str, max_chars: int = 40000) -> str:
    snippet = text if len(text) <= max_chars else text[:max_chars] + "\n\n[truncated]"
    return TREE_USER_TEMPLATE.format(text=snippet)
