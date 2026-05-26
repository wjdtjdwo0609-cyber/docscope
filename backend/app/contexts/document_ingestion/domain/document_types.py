"""Document ingestion type rules shared by DocScope use cases."""

MARKDOWN_TYPES = {"md", "markdown", "txt"}
EXPORTABLE_TYPES = {"docx", "hwp", "hwpx", "odt", "pptx", "rtf", "pdf"}
DIAGRAM_CANDIDATE_TYPES = MARKDOWN_TYPES | EXPORTABLE_TYPES
