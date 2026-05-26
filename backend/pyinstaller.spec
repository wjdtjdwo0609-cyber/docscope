# PyInstaller spec for the DocScope backend sidecar.
#
# Bundles: fastapi, uvicorn, pydantic, httpx, pymupdf, markdown-it-py,
# python-multipart — and our own app.* package. Intentionally EXCLUDES the
# heavy ML deps (mlx, mlx-lm, mlx-vlm, mlx-whisper, torch, numba). Those
# are imported lazily in mlx_client.py / transcribe.py; if the user wants
# MLX / voice memo they install those into a user-site Python after the
# fact, or we keep the Ollama default which needs nothing bundled.
#
# Build:  pyinstaller pyinstaller.spec --clean --noconfirm

# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

hidden = []
hidden += collect_submodules("uvicorn")
hidden += collect_submodules("uvicorn.lifespan")
hidden += collect_submodules("uvicorn.protocols")
hidden += collect_submodules("uvicorn.loops")
hidden += collect_submodules("uvicorn.logging")
hidden += collect_submodules("fastapi")
hidden += collect_submodules("pydantic")
hidden += collect_submodules("httpx")
hidden += collect_submodules("httpcore")
hidden += collect_submodules("markdown_it")
hidden += collect_submodules("mdit_py_plugins")
hidden += ["multipart", "multipart.multipart"]  # python-multipart
hidden += ["email_validator"]
hidden += ["app", "app.main"]
hidden += collect_submodules("app")

datas = []
datas += collect_data_files("fastapi")
datas += collect_data_files("pydantic")

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # heavy optional deps — kept out of the bundle
        "mlx", "mlx_lm", "mlx_vlm", "mlx_whisper",
        "torch", "torchaudio", "torchvision",
        "numba", "tiktoken", "scipy",
        "PIL", "matplotlib",
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="docscope-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
