#!/bin/bash
# DocScope launcher — double-click to start the app in dev mode.
# Closes with the app. If it exits with an error, the window stays open so
# you can read it.

set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/frontend"

# Rust toolchain was symlinked into ~/.local/bin; make sure it's on PATH even
# when launched from Finder (which doesn't source the usual interactive rc files).
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

# Friendly startup check: Ollama is needed for most AI features.
if ! curl -s --max-time 1 http://localhost:11434/api/tags > /dev/null 2>&1; then
  echo "⚠︎  Ollama가 응답하지 않아요 (http://localhost:11434)."
  echo "   터미널에서  ollama serve  를 먼저 실행하거나, 앱 설정에서 MLX 백엔드로 바꾸세요."
  echo ""
fi

echo "▶︎ DocScope 기동 중…  (창을 닫으면 앱도 종료됩니다)"
echo ""

npm run tauri dev
status=$?

if [ $status -ne 0 ]; then
  echo ""
  echo "✘  DocScope 가 오류로 종료됐어요 (exit $status)."
  echo "   위 로그를 확인하고 엔터로 창을 닫으세요."
  read -r _
fi
