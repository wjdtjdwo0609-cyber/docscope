import os

import uvicorn

if __name__ == "__main__":
    # Dev reload: watch backend/app/ so code edits hot-reload without Tauri restart.
    # Disable by setting DOCSCOPE_NO_RELOAD=1 (e.g. in packaged builds).
    reload = os.environ.get("DOCSCOPE_NO_RELOAD") != "1"
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8765,
        reload=reload,
        reload_dirs=["app"] if reload else None,
        log_level="info",
    )
