import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ...application import settings_service
from .routers import ai, documents, system, workspace

_log = logging.getLogger("docscope.errors")


def create_app() -> FastAPI:
    app = FastAPI(title="DocScope Backend", version="0.2.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        tb = traceback.format_exc()
        _log.exception("unhandled error in %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": {
                    "type": exc.__class__.__name__,
                    "message": str(exc) or exc.__class__.__name__,
                    "path": request.url.path,
                    "method": request.method,
                    "traceback": tb,
                }
            },
        )

    @app.on_event("startup")
    def _startup() -> None:
        settings_service.initialize_defaults()

    app.include_router(system.router)
    app.include_router(workspace.router)
    app.include_router(documents.router)
    app.include_router(ai.router)
    return app

