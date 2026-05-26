from fastapi import APIRouter

from ....application import settings_service
from ..schemas import SettingsBody

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return settings_service.health()


@router.get("/models")
async def list_installed_models() -> dict:
    return await settings_service.list_installed_models()


@router.get("/settings")
def get_settings() -> dict:
    return settings_service.get_settings()


@router.put("/settings")
def update_settings(body: SettingsBody) -> dict:
    return settings_service.update_settings(body.model_dump(exclude_none=True))


@router.get("/mlx/status")
def mlx_status() -> dict:
    return settings_service.mlx_status()


@router.post("/mlx/unload")
def mlx_unload() -> dict:
    return settings_service.mlx_unload()

