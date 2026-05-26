from fastapi import APIRouter

from ....application import annotation_service, diagram_service, document_service
from ..schemas import (
    ActiveDiagramBody,
    AddHighlightBody,
    DeleteHighlightBody,
    DiagramGenBody,
    MoveNodeBody,
    NodeMemoBody,
    RelPathBody,
    RenameNodeBody,
    VerifyOcrBody,
)

router = APIRouter()


@router.post("/documents/open")
def open_document(body: RelPathBody) -> dict:
    return document_service.open_document(body.rel_path)


@router.post("/documents/convert")
async def convert_document(body: RelPathBody) -> dict:
    return await document_service.convert_document(body.rel_path)


@router.post("/documents/delete")
def delete_document(body: RelPathBody) -> dict:
    return document_service.delete_document(body.rel_path)


@router.post("/documents/verify-ocr")
async def verify_ocr(body: VerifyOcrBody) -> dict:
    return await document_service.verify_ocr(body.rel_path, sample_size=body.sample_size)


@router.post("/documents/diagrams/generate")
async def generate_diagram(body: DiagramGenBody) -> dict:
    return await diagram_service.generate_diagram(
        body.rel_path,
        body.kind,
        regenerate=body.regenerate,
    )


@router.post("/documents/diagrams/active")
def set_active(body: ActiveDiagramBody) -> dict:
    return document_service.set_active_diagram(body.rel_path, body.kind)


@router.post("/documents/source")
def document_source(body: RelPathBody) -> dict:
    return document_service.document_source(body.rel_path)


@router.post("/documents/nodes/move")
def move_node(body: MoveNodeBody) -> dict:
    return annotation_service.move_node(body.rel_path, body.node_id, body.x, body.y, kind=body.kind)


@router.post("/documents/nodes/rename")
def rename_node(body: RenameNodeBody) -> dict:
    return annotation_service.rename_node(
        body.rel_path,
        body.node_id,
        body.new_label,
        kind=body.kind,
    )


@router.post("/documents/memos/node/upsert")
def upsert_node_memo(body: NodeMemoBody) -> dict:
    return annotation_service.upsert_node_memo(body.rel_path, body.node_id, body.content)


@router.post("/documents/highlights/add")
def add_highlight(body: AddHighlightBody) -> dict:
    return annotation_service.add_highlight(
        body.rel_path,
        body.text,
        prefix=body.prefix,
        suffix=body.suffix,
        color=body.color,
    )


@router.post("/documents/highlights/delete")
def delete_highlight(body: DeleteHighlightBody) -> dict:
    return annotation_service.delete_highlight(body.rel_path, body.highlight_id)
