# KOGL 추정 API 사용 예제

이 문서는 업체 전달용 참고 자료입니다.
현재 제공되는 FastAPI 서버의 API 사용 예제를 별도 파일로 분리한 것입니다.

## 1. 기본 서버 주소 예시

- 기본 예시: `http://127.0.0.1:3410`
- 운영 환경에서는 업체 서버 주소로 변경해서 사용합니다.

## 2. 주요 API

### 2.1 헬스체크
- Method: `GET`
- URL: `/api/health`

예시:
```bash
curl http://127.0.0.1:3410/api/health
```

### 2.2 엔진 목록 조회
- Method: `GET`
- URL: `/api/engines`

예시:
```bash
curl http://127.0.0.1:3410/api/engines
```

### 2.3 현재 설정 조회
- Method: `GET`
- URL: `/api/settings`

예시:
```bash
curl http://127.0.0.1:3410/api/settings
```

### 2.4 설정 저장
- Method: `POST`
- URL: `/api/settings`
- Content-Type: `application/json`

요청 예시:
```json
{
  "selected_engine_id": "kogl_new",
  "auto_detect_form": true,
  "prediction_threshold": 0.55,
  "evidence_threshold": 0.30,
  "max_evidence_sentences": 10,
  "strip_article_titles": true,
  "normalize_whitespace": true,
  "remove_page_artifacts": true,
  "max_length": 512
}
```

curl 예시:
```bash
curl -X POST http://127.0.0.1:3410/api/settings \
  -H "Content-Type: application/json" \
  -d "{\"selected_engine_id\":\"kogl_new\",\"auto_detect_form\":true,\"prediction_threshold\":0.55,\"evidence_threshold\":0.30,\"max_evidence_sentences\":10,\"strip_article_titles\":true,\"normalize_whitespace\":true,\"remove_page_artifacts\":true,\"max_length\":512}"
```

### 2.5 추정 실행
- Method: `POST`
- URL: `/api/predict`
- Content-Type: `application/json`

최소 요청 예시:
```json
{
  "text": "계약서 본문 전체 텍스트"
}
```

전체 요청 예시:
```json
{
  "engine_id": "kogl_new",
  "text": "제1조 (목적) 본 계약은... 대상저작물은 비영리 목적에 한하여 사용할 수 있다. 이용자는 출처를 표시하여야 한다. 변경 및 편집은 허용된다.",
  "file_name": "sample_contract.txt",
  "strip_article_titles": true,
  "normalize_whitespace": true,
  "remove_page_artifacts": true,
  "prediction_threshold": 0.55,
  "evidence_threshold": 0.30,
  "max_evidence_sentences": 10,
  "auto_detect_form": true,
  "max_length": 512
}
```

curl 예시:
```bash
curl -X POST http://127.0.0.1:3410/api/predict \
  -H "Content-Type: application/json" \
  -d @predict_request_sample.json
```

## 3. 응답 예시

```json
{
  "ok": true,
  "file_name": "sample_contract.txt",
  "device": "cpu",
  "selected_engine_id": "kogl_new",
  "selected_engine_name": "KOGL-KLUE-Base New",
  "resolved_engine_id": "kogl_new",
  "resolved_engine_name": "KOGL-KLUE-Base New",
  "resolved_model_dir": "D:\\kogl2026\\best_model",
  "detected_form_type": "구형",
  "preprocessed_text": "본 계약은 ...",
  "predicted_type": "유형2",
  "predicted_display": "유형2",
  "predicted_description": "출처표시 + 비영리 + 변경허용",
  "confidence": 0.812345,
  "probabilities": {
    "유형1": 0.052341,
    "유형2": 0.812345,
    "유형3": 0.081200,
    "유형4": 0.054114
  },
  "evidence_sentences": [
    {
      "sentence": "대상저작물은 비영리 목적에 한하여 사용할 수 있다.",
      "best_type": "유형2",
      "score": 0.912345
    },
    {
      "sentence": "이용자는 출처를 표시하여야 한다.",
      "best_type": "유형2",
      "score": 0.664211
    }
  ],
  "settings_used": {
    "selected_engine_id": "kogl_new",
    "auto_detect_form": true,
    "prediction_threshold": 0.55,
    "evidence_threshold": 0.30,
    "max_evidence_sentences": 10,
    "strip_article_titles": true,
    "normalize_whitespace": true,
    "remove_page_artifacts": true,
    "max_length": 512
  },
  "settings_path": "app_data\\kogl_ui_settings.json"
}
```

## 4. 구현 시 참고사항

1. 실제 연동은 `/api/predict`만 알아도 가능하지만, 운영 안정성을 위해 `/api/health`, `/api/engines`, `/api/settings`도 같이 사용하는 것이 좋습니다.
2. `predicted_type`는 최종 추정 라벨입니다.
3. `confidence`는 최종 추정 신뢰도입니다.
4. `evidence_sentences`는 문장 단위 근거 목록입니다.
5. `predicted_display`는 임계값 미달 시 `유형2 (임계값 미달)` 형태로 반환될 수 있습니다.
6. `auto_detect_form=true`이면 원문에서 신형/구형을 감지한 뒤 해당 형식의 엔진으로 자동 전환될 수 있습니다.
7. 텍스트 전처리 옵션은 요청마다 override할 수 있습니다.

## 5. 권장 전달 구성

- `best_model` 폴더
- FastAPI 서버 소스
- 본 문서(`API_사용예제.md`)
- 샘플 요청 JSON(`predict_request_sample.json`)
- Python 클라이언트 예제(`api_client_example.py`)
