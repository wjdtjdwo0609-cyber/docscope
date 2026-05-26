#!/usr/bin/env bash
# Build the backend into a standalone binary and copy it into the Tauri
# sidecar location so `npm run tauri build` picks it up.
#
# Run from the repo root:
#   ./scripts/build-backend.sh

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"
VENV_PY="$REPO_ROOT/.venv_mac/bin/python"
BINARIES_DIR="$REPO_ROOT/frontend/src-tauri/binaries"

if [ ! -x "$VENV_PY" ]; then
  echo "error: venv python not found at $VENV_PY" >&2
  echo "       create a venv and install requirements.txt first." >&2
  exit 1
fi

# Target triple — Tauri matches "<base-name>-<triple>" when bundling.
case "$(uname -s)/$(uname -m)" in
  Darwin/arm64)   TRIPLE="aarch64-apple-darwin" ;;
  Darwin/x86_64)  TRIPLE="x86_64-apple-darwin" ;;
  Linux/x86_64)   TRIPLE="x86_64-unknown-linux-gnu" ;;
  Linux/aarch64)  TRIPLE="aarch64-unknown-linux-gnu" ;;
  *) echo "error: unsupported platform: $(uname -s)/$(uname -m)" >&2; exit 1 ;;
esac

echo "[build-backend] target triple: $TRIPLE"
echo "[build-backend] running PyInstaller…"
cd "$BACKEND_DIR"
"$VENV_PY" -m PyInstaller pyinstaller.spec --clean --noconfirm

SRC="$BACKEND_DIR/dist/docscope-backend"
DST="$BINARIES_DIR/docscope-backend-$TRIPLE"

mkdir -p "$BINARIES_DIR"
cp "$SRC" "$DST"
chmod +x "$DST"

echo "[build-backend] sidecar binary: $DST"
echo "[build-backend] size: $(du -h "$DST" | cut -f1)"
echo "[build-backend] done. next step:  cd frontend && npm run tauri build"
