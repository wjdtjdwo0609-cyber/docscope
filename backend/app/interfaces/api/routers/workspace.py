from typing import Optional

from fastapi import APIRouter

from ....application import bulk_service, diagram_service, workspace_service
from ..schemas import (
    BulkDiagramBody,
    BulkExportBody,
    CreateMocBody,
    ImportUrlBody,
    OpenWorkspaceBody,
    SemanticSearchBody,
    SuggestLinksBody,
)

router = APIRouter()


@router.post("/workspace/open")
def open_workspace(body: OpenWorkspaceBody) -> dict:
    return workspace_service.open_workspace(body.path)


@router.get("/workspace")
def current_workspace() -> dict:
    return workspace_service.current_workspace()


@router.post("/workspace/refresh")
def refresh_workspace() -> dict:
    return workspace_service.refresh_workspace()


@router.post("/workspace/close")
def close_workspace() -> dict:
    return workspace_service.close_workspace()


@router.post("/workspace/moc/create")
def create_moc(body: CreateMocBody) -> dict:
    return workspace_service.create_moc(
        body.name,
        tag=body.tag,
        title_value=body.title,
        extra_links=body.extra_links,
    )


@router.post("/workspace/import-url")
def import_url_endpoint(body: ImportUrlBody) -> dict:
    return workspace_service.import_url_to_workspace(body.url)


@router.get("/workspace/bulk-export-status")
def bulk_export_status() -> dict:
    return bulk_service.bulk_export_status()


@router.get("/workspace/bulk-generate-status")
def bulk_generate_status() -> dict:
    return diagram_service.bulk_generate_status()


@router.post("/workspace/bulk-export-md")
async def bulk_export_md(body: BulkExportBody) -> dict:
    return await bulk_service.bulk_export_md(
        include_pdf=body.include_pdf,
        overwrite=body.overwrite,
    )


@router.post("/workspace/bulk-generate-diagrams")
async def bulk_generate_diagrams(body: BulkDiagramBody) -> dict:
    return await diagram_service.bulk_generate_diagrams(
        kinds=body.kinds,
        overwrite=body.overwrite,
        min_chars=body.min_chars,
        convert_unconverted=body.convert_unconverted,
    )


@router.get("/workspace/overview")
def workspace_overview(folder: Optional[str] = None) -> dict:
    return workspace_service.workspace_overview(folder=folder)


@router.get("/workspace/tags")
def workspace_tags() -> dict:
    return workspace_service.workspace_tags()


@router.get("/workspace/backlinks")
def workspace_backlinks(target: str) -> dict:
    return workspace_service.workspace_backlinks(target)


@router.get("/workspace/node-labels")
def workspace_node_labels() -> dict:
    return workspace_service.workspace_node_labels()


@router.post("/workspace/suggest-links")
async def suggest_links(body: SuggestLinksBody) -> dict:
    return await workspace_service.suggest_links(
        body.rel_path,
        body.node_id,
        limit=body.limit,
        min_score=body.min_score,
    )


@router.post("/workspace/search")
async def semantic_search(body: SemanticSearchBody) -> dict:
    return await workspace_service.semantic_search(
        body.query,
        limit=body.limit,
        min_score=body.min_score,
    )


@router.post("/workspace/reindex")
async def workspace_reindex() -> dict:
    return await workspace_service.workspace_reindex()
