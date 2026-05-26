# DocScope

폴더를 열면 안에 있는 PDF / Markdown / DOCX / URL-imported 문서를 자동으로 구조도(트리·마인드맵·플로우차트)로 변환하고, 노드마다 마크다운 메모 + 태그 + `[[wikilink]]` + AI 어시스트까지 되는 로컬 데스크톱 앱입니다. 전부 온디바이스(Ollama / MLX)로 돌아갑니다.

## 핵심 동작 방식

**워크스페이스 = 폴더 하나.** VS Code처럼 폴더를 열면 좌측에 지원 파일이 트리로 나열됩니다. 파일을 클릭하면:

- 처음이면 → 즉시 변환 후 캔버스에 표시
- 이미 변환돼있으면 → 즉시 로드 (재분석 없음)

**저장은 하이브리드 2종:**

1. `<workspace>/.docscope/<rel_path>.json` — 앱이 읽고 쓰는 권위 있는 상태 (다이어그램별 노드/엣지/좌표, 노드 메모·태그·wikilink, 하이라이트 전부)
2. `<원본 옆>/<stem>.docscope.md` — Mermaid 구조도 + 메모 + `[[wikilink]]` 가 자동 출력되는 뷰어용 마크다운. GitHub·Obsidian·VS Code 프리뷰에서 그대로 렌더됩니다.

**Obsidian 공존:** 같은 워크스페이스 폴더를 Obsidian에서 열면 DocScope가 생성한 `.docscope.md` + 사용자가 쓴 `[[링크]]` 가 Obsidian 그래프 뷰에 그대로 반영됩니다. DocScope는 자동 구조화에, Obsidian은 자유 링크 그래프 탐색에 집중하는 역할 분담.

## 기능

### 문서 임포트
- PDF (pymupdf + Ollama VLM OCR 하이브리드, 스캔 PDF도 지원)
- Markdown / MARKDOWN / TXT (heading 기반 fast-path)
- DOCX (`python-docx`, heading 구조 fast-path)
- URL (`trafilatura` 로 본문 추출 → 워크스페이스 루트에 `<slug>.md` 저장)

### 다이어그램 (3종)
- **트리** (기본) — 계층 구조
- **마인드맵** — 트리와 같은 노드 ID 공유, 방사형 레이아웃
- **플로우차트** — 절차형 문서 분석 (start/step/decision/end), TB 레이아웃

### 캔버스
- 노드 드래그 → 좌표 자동 저장
- Apple HIG 스타일 UI (SF Pro · backdrop-filter glass · 시스템 블루 accent)
- 깊이별 컬러 스트립 (트리 1~3단계 시각 구분)
- ≥200 노드에서 자동 virtualize

### 메모 (노드별 마크다운)
- 분할/편집/미리보기 탭
- 자동 저장 (500ms 디바운스)
- **AI 도구** — 정리·확장·요약·자유 프롬프트 (Ollama/MLX)
- **`[[wikilink]]` 자동완성** — `[[` 타이핑 → 워크스페이스 전체 노드 라벨 팝오버
- **`#태그`** 자동 파싱 → 사이드바 태그 패널에 집계
- **백링크 패널** — 현재 노드를 `[[참조]]` 하는 모든 메모 자동 탐지

### 원본 뷰어 (우측 탭)
- MD/DOCX/URL → 마크다운 렌더
- PDF → 캐시된 OCR 텍스트
- **하이라이트** — 텍스트 드래그 선택 → 4색 palette 중 선택 → sidecar에 앵커 저장, 재방문 시 복원. 클릭으로 삭제

### 워크스페이스 전체
- **📊 전체 보기** — 변환된 모든 문서를 한 캔버스에 타일링, 노드 클릭으로 해당 문서 점프
- **폴더별 오버뷰** — 사이드바 폴더 hover 시 📊 버튼 → 해당 폴더만 필터링
- **🧭 Obsidian에서 열기** — `obsidian://open?path=<workspace>` 로 현재 폴더 Vault 열기

### MOC (Maps of Content)
- `*.moc.md` 파일은 LLM 변환 없이 **MocViewer** 로 바로 열림 — 마크다운 + `[[링크]]` 클릭 탐색
- **태그 승급** — 태그 count ≥ 3 이면 사이드바에 "+" 버튼 등장 → `<태그>.moc.md` 자동 생성, 해당 태그 붙은 모든 노드가 wikilink seed로 채워짐

### AI 백엔드
- **Ollama** (기본, `localhost:11434`) — `gemma4:31b` / `qwen2.5vl:7b` 등 설치된 모델 자동 노출
- **MLX** (선택) — `mlx-lm` (텍스트), `mlx-vlm` (OCR). 설정에서 각 슬롯별 백엔드 전환. 모델 경로는 HF repo (`mlx-community/gemma-4-27b-it-4bit` 등). 첫 호출에 다운로드, 이후 메모리 상주

## 프로젝트 구조

```
DocScope/
├── frontend/                          # Tauri 2 + React + TS + React Flow
│   └── src-tauri/                     # Rust 셸 (앱 시작 시 Python 백엔드 스폰)
├── backend/                           # Python FastAPI
│   ├── app/
│   │   ├── main.py                    # FastAPI composition root
│   │   ├── contexts/                  # DDD bounded contexts (문서 수집, 워크스페이스, 메모/링크, 다이어그램)
│   │   ├── domain/                    # 기존 import 호환용 thin adapters
│   │   ├── application/               # 유스케이스 서비스 (workspace/document/diagram/AI)
│   │   ├── interfaces/api/            # FastAPI 라우터 + 요청 스키마
│   │   ├── workspace.py               # 폴더 스캔 (.moc.md 특수 인식)
│   │   ├── tagging.py                 # #tag / [[wikilink]] 파싱
│   │   ├── storage/
│   │   │   ├── sidecar.py             # .docscope/*.json CRUD
│   │   │   └── mermaid.py             # .docscope.md 렌더 (wikilinks 포함)
│   │   ├── ingest/{pdf,markdown,docx,url}.py
│   │   ├── analyze/structure.py       # tree LLM 프롬프트
│   │   ├── diagram/{tree,mindmap,flow}.py
│   │   ├── llm/{ollama,mlx_client,dispatcher}.py
│   │   └── db.py                      # 설정 + 워크스페이스 히스토리
│   └── data/
│       ├── docscope.db
│       └── cache/<md5>.txt            # PDF OCR 캐시
└── .venv_mac/
```

## 실행

### 설치 의존성
- macOS Apple Silicon
- Node 20+
- Rust 1.80+ (`cargo` / `rustc` PATH에)
- Python 3.11+
- Ollama (`brew install ollama` 또는 https://ollama.com)
  - `ollama pull qwen2.5vl:7b` (OCR)
  - `ollama pull gemma4:31b` (구조 추출)
- (선택) **Obsidian** — https://obsidian.md. 🧭 버튼 동작에만 필요
- (선택) MLX 쓰려면 `mlx-lm`, `mlx-vlm` — `requirements.txt` 에 포함됨

### 실행
```bash
cd DocScope
python3 -m venv .venv_mac
source .venv_mac/bin/activate
pip install -r backend/requirements.txt

cd frontend
npm install
npm run tauri dev
```

또는 `DocScope.command` 파일을 Finder에서 더블클릭 (Ollama 가동 체크 + 친절한 에러 메시지 포함).

Tauri가 Python 백엔드(`127.0.0.1:8765`)를 자동 스폰·종료합니다.

## 백엔드 API (요약)

워크스페이스 기반. 모든 문서는 현재 워크스페이스 루트 기준 `rel_path` 로 식별.

| Endpoint | 설명 |
|---|---|
| `GET /health` | 헬스체크 |
| `GET /models` | Ollama 설치 모델 |
| `GET/PUT /settings` | Ollama/MLX 백엔드·모델 선택 |
| `GET /mlx/status` · `POST /mlx/unload` | MLX 캐시 현황·언로드 |
| `POST /workspace/open` · `GET /workspace` · `POST /workspace/refresh` | 워크스페이스 CRUD |
| `POST /workspace/import-url` `{url}` | trafilatura로 페이지 추출 후 저장 |
| `POST /workspace/moc/create` `{name, tag?, title?}` | `<name>.moc.md` 생성 |
| `GET /workspace/overview?folder=<path>` | 전체/폴더별 타일링 뷰 |
| `GET /workspace/tags` | 태그 집계 + occurrences |
| `GET /workspace/backlinks?target=<label>` | `[[label]]` 역 인덱스 |
| `GET /workspace/node-labels` | 전체 노드 라벨 (자동완성용) |
| `POST /documents/open` · `/convert` · `/delete` | 문서 CRUD |
| `POST /documents/source` | 원본 텍스트 반환 (타입별 렌더 힌트 포함) |
| `POST /documents/diagrams/generate` `{rel_path, kind}` | 마인드맵·플로우 생성 |
| `POST /documents/diagrams/active` `{rel_path, kind}` | 기본 보기 다이어그램 기억 |
| `POST /documents/nodes/move` · `/memos/node/upsert` | 노드 드래그 / 메모 저장 |
| `POST /documents/highlights/add` · `/delete` | 하이라이트 |
| `POST /ai/memo` `{action, content, prompt?}` | 정리·확장·요약·프롬프트 |

## 저장 스키마 (v2)

사이드카 JSON 예시:
```jsonc
{
  "version": 2,
  "source": "notes/foo.pdf",
  "type": "pdf",
  "title": "Foo Paper",
  "diagrams": {
    "tree":    { "nodes": [...], "edges": [...], "generated_at": ... },
    "mindmap": { "nodes": [...], "edges": [...], "generated_at": ... },
    "flow":    { "nodes": [...], "edges": [...], "raw": { "steps": [...] } }
  },
  "active_diagram": "tree",
  "node_memos": {
    "<node-uuid>": { "content": "# 메모\n[[다른 노드]]\n#태그", "updated_at": ..., "tags": ["태그"], "wikilinks": ["다른 노드"] }
  },
  "highlights": [
    { "id": "hl-...", "text": "...", "prefix": "...", "suffix": "...", "color": "yellow", "created_at": ... }
  ],
  "models": { "structure": "gemma4:31b", "structure_backend": "ollama", "ocr": "qwen2.5vl:7b" }
}
```

v1 파일은 로드 시 자동으로 v2 로 마이그레이션됩니다.

## 남은 로드맵

- **Phase 6**: `tauri build` + PyInstaller 로 Python 백엔드 번들링 → 독립 실행 `.app` / `.dmg` 배포
- 선택: Obsidian URI scheme 을 활용한 특정 노트/그래프 딥링크

계획 원본: `~/.claude/plans/parallel-wiggling-tower.md`
