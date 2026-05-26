# DocScope DDD Modularization

DocScope는 워크스페이스 폴더 안의 문서를 구조화하고, 다이어그램·메모·태그·wikilink·AI 보조를 결합하는 로컬 데스크톱 앱입니다. DDD 기준의 핵심 경계는 `ingest / diagram / storage` 같은 기술 폴더가 아니라 "문서를 지식 작업 단위로 어떻게 다룰 것인가"입니다.

## Context Map

```text
backend/app/
├── contexts/
│   ├── document_ingestion/
│   │   └── domain/
│   │       └── document_types.py
│   ├── workspace_catalog/
│   │   ├── domain/
│   │   │   └── file_catalog.py
│   │   └── application/
│   │       └── workspace_catalog_service.py
│   ├── knowledge_annotation/
│   │   └── domain/
│   │       ├── markup.py
│   │       └── wikilinks.py
│   └── diagram_generation/
│       └── domain/
│           └── tree_normalization.py
├── application/
├── interfaces/api/
├── ingest/
├── diagram/
├── llm/
└── storage/
```

## Bounded Contexts

### Document Ingestion

DocScope가 지원하는 문서 타입과 변환 후보 언어를 소유합니다.

- `MARKDOWN_TYPES`: Markdown/TXT fast-path 대상
- `EXPORTABLE_TYPES`: 원문을 Markdown으로 export할 수 있는 구조 문서/PDF
- `DIAGRAM_CANDIDATE_TYPES`: 대량 다이어그램 생성 후보 타입

실제 PDF/DOCX/HWP/PPTX 파서는 외부 라이브러리 의존이 있으므로 기존 `ingest/` adapter에 남겨두었습니다.

### Workspace Catalog

사용자가 연 폴더를 DocScope 워크스페이스 카탈로그로 해석합니다.

- `file_catalog.scan`: 지원 파일, MOC 파일, ignore directory, sidecar markdown 제외 규칙
- `workspace_catalog_service.scan_workspace`: sidecar 저장소의 converted 상태를 결합한 application projection

도메인 규칙은 파일 시스템 scan 의미만 알고, `.docscope/*.json` 조회는 application service가 storage adapter를 통해 수행합니다.

### Knowledge Annotation

노드 메모 안의 지식 연결 언어를 소유합니다.

- `markup.extract_tags`: fenced code/headings를 제외한 `#tag` 추출
- `markup.extract_wikilinks`: `[[target|alias]]`를 target 중심으로 추출
- `wikilinks.rewrite_wikilinks`: 노드 rename 시 기존 wikilink target 갱신

### Diagram Generation

문서 구조를 다이어그램으로 만들기 전에 tree shape를 DocScope schema로 정규화합니다.

- `tree_normalization.sanitize_tree`: LLM/outline 결과를 `{title, summary, children}` 형태로 보정

레이아웃 계산(`diagram/tree.py`, `diagram/mindmap.py`)과 LLM flow 생성(`diagram/flow.py`)은 아직 adapter/application 성격이 섞여 있어 기존 위치를 유지했습니다.

## Compatibility Adapters

기존 import와 기능 표면을 깨지 않기 위해 아래 모듈은 얇은 재수출 adapter로 남겨두었습니다.

- `app/tagging.py` -> `contexts/knowledge_annotation/domain/markup.py`
- `app/workspace.py` -> `contexts/workspace_catalog/application/workspace_catalog_service.py`
- `app/domain/document_types.py` -> `contexts/document_ingestion/domain/document_types.py`
- `app/domain/tree.py` -> `contexts/diagram_generation/domain/tree_normalization.py`
- `app/domain/wikilinks.py` -> `contexts/knowledge_annotation/domain/wikilinks.py`

## Dependency Rule

```text
interfaces/api -> application -> contexts/*/application -> contexts/*/domain
application -> storage / ingest / llm adapters when external IO is required
contexts/*/domain -> Python stdlib only
storage / ingest / llm -> may depend on infrastructure libraries
```

## Next Refactoring Candidates

- `diagram/tree.py`와 `diagram/mindmap.py`의 순수 레이아웃 정책을 `diagram_generation/domain`으로 이동
- `diagram/flow.py`에서 LLM 호출과 flow layout 변환을 application/domain으로 분리
- `application/workspace_service.py`의 MOC 생성/태그 집계를 `knowledge_annotation/application`으로 이동
- `ingest/*`를 `document_ingestion/infrastructure` adapter로 단계적 이동
