# DocScope DDD Moduleization

DocScope는 문서 ingestion, workspace catalog, annotation, diagram generation을 다루는 문서 분석 앱이다. DDD 경계는 backend/frontend가 아니라 문서를 수집하고, 작업공간을 찾고, 지식 주석을 만들고, 구조를 시각화하는 업무 능력이다.

## Bounded Contexts

### document_ingestion

문서 유형과 변환 가능한 입력 언어를 소유한다.

- `backend/app/contexts/document_ingestion/domain/document_types.py`

### workspace_catalog

작업공간 파일 목록과 변환 산출물 표시 규칙을 소유한다.

- `domain/file_catalog.py`
- `application/workspace_catalog_service.py`

### knowledge_annotation

마크업, 태그, wiki link 같은 지식 주석 규칙을 소유한다.

- `domain/markup.py`
- `domain/wikilinks.py`

### diagram_generation

문서/지식 구조를 diagram tree로 정규화하는 규칙을 소유한다.

- `domain/tree_normalization.py`

## Adapter Boundary

- `backend/app/application/*`: 기존 API use case adapter
- `backend/app/storage/*`: sidecar/file storage infrastructure
- `backend/app/domain/*`, `backend/app/tagging.py`, `backend/app/workspace.py`: 기존 import 호환 adapter

## Verification

- `PYTHONPATH=backend .venv_mac/bin/python -m unittest discover -s backend/tests`
- `PYTHONPATH=backend .venv_mac/bin/python -m compileall -q backend/app`

