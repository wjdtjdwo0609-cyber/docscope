from typing import Optional

from pydantic import BaseModel


class SettingsBody(BaseModel):
    structure_backend: Optional[str] = None
    structure_model: Optional[str] = None
    structure_model_mlx: Optional[str] = None
    ocr_backend: Optional[str] = None
    ocr_model: Optional[str] = None
    ocr_model_mlx: Optional[str] = None


class OpenWorkspaceBody(BaseModel):
    path: str


class CreateMocBody(BaseModel):
    name: str
    tag: Optional[str] = None
    title: Optional[str] = None
    extra_links: Optional[list[str]] = None


class ImportUrlBody(BaseModel):
    url: str


class RelPathBody(BaseModel):
    rel_path: str


class VerifyOcrBody(BaseModel):
    rel_path: str
    sample_size: Optional[int] = 5


class BulkExportBody(BaseModel):
    include_pdf: bool = False
    overwrite: bool = False


class DiagramGenBody(BaseModel):
    rel_path: str
    kind: str
    regenerate: bool = False


class BulkDiagramBody(BaseModel):
    kinds: Optional[list[str]] = None
    overwrite: bool = False
    min_chars: Optional[int] = 200
    convert_unconverted: bool = True


class ActiveDiagramBody(BaseModel):
    rel_path: str
    kind: str


class MoveNodeBody(BaseModel):
    rel_path: str
    node_id: str
    x: float
    y: float
    kind: str = "tree"


class RenameNodeBody(BaseModel):
    rel_path: str
    node_id: str
    new_label: str
    kind: str = "tree"


class NodeMemoBody(BaseModel):
    rel_path: str
    node_id: str
    content: str


class AddHighlightBody(BaseModel):
    rel_path: str
    text: str
    prefix: str = ""
    suffix: str = ""
    color: str = "yellow"


class DeleteHighlightBody(BaseModel):
    rel_path: str
    highlight_id: str


class MemoAIBody(BaseModel):
    action: str
    content: str
    prompt: Optional[str] = None


class SuggestTagsBody(BaseModel):
    content: str
    existing_tags: Optional[list[str]] = None
    workspace_tags: Optional[list[str]] = None


class SuggestLinksBody(BaseModel):
    rel_path: str
    node_id: str
    limit: Optional[int] = 6
    min_score: Optional[float] = 0.55


class SemanticSearchBody(BaseModel):
    query: str
    limit: Optional[int] = 8
    min_score: Optional[float] = 0.45

