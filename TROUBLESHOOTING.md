# Troubleshooting

DocScope는 백엔드, 프론트엔드, 문서 처리 도구, Ollama 같은 로컬 AI 런타임이 함께 움직입니다. 문제가 나면 먼저 어느 계층에서 멈췄는지 분리하세요.

## 빠른 점검

```bash
# 백엔드 의존성
cd backend
pip install -r requirements.txt

# 프론트엔드 의존성
cd ../frontend
npm install
```

macOS에서는 `DocScope.command`를 실행하면 Ollama 상태와 기본 오류 메시지를 함께 확인할 수 있습니다.

## 자주 나는 문제

| 증상 | 확인할 것 | 해결 |
| --- | --- | --- |
| Ollama 연결 실패 | Ollama 앱/서버 실행 여부, 모델 pull 여부 | `ollama list`로 모델을 확인하고 필요한 모델을 `ollama pull` |
| 문서 업로드 후 분석 실패 | 파일 형식, 파일 크기, PDF 텍스트 추출 가능 여부 | 작은 PDF나 텍스트 파일로 먼저 재현하고 스캔 PDF는 OCR 경로 확인 |
| 백엔드 API 오류 | backend 로그, `.env`, 포트 충돌 | 백엔드를 단독 실행해 stack trace를 확인하고 사용 중인 포트를 변경 |
| 프론트엔드가 API를 못 찾음 | API base URL, CORS, dev server 주소 | 프론트엔드 환경변수와 백엔드 실제 포트를 맞춤 |
| 다이어그램 생성이 비어 있음 | 입력 문서 chunk, 모델 응답, Mermaid 문법 | 원문 chunk를 줄여 재시도하고 Mermaid 파서 오류를 확인 |

## 데이터 처리 문제

- 원본 파일 이름에 특수문자가 많으면 단순한 영문 파일명으로 바꿔 재시도합니다.
- 같은 문서를 여러 번 넣을 때는 이전 ingestion 캐시나 DB row가 중복되지 않았는지 확인합니다.
- 개인정보가 포함된 문서는 외부 모델로 보내지 않도록 provider 설정을 먼저 확인합니다.

## 이슈를 남길 때

- 실행한 백엔드/프론트엔드 명령
- 문서 형식과 대략적인 크기
- 사용한 모델 이름
- 브라우저 콘솔 오류와 백엔드 stack trace
