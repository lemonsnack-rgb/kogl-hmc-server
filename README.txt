KOGL 추정 모델

1. 개요
- FastAPI + HTML 기반 웹서비스
- 엔진(통합 모델)
- 설정값 파일 저장
- 실제 HuggingFace 모델(best_model 폴더) 로드
- 근거 문장은 각 문장을 개별 추론하여 상위 점수 순으로 최대 10개 표시

2. 배포파일 
배포폴더
 ├─ KOGL_Inference.exe
 ├─ app_data
 │   ├─ kogl_engines.json  //엔진 파일 폴더 지정
 │   └─ kogl_ui_settings.json //임계값 설정
 └─ best_model      == 신/구 계약서 통합 학습모델
     ├─ config.json
     ├─ model.safetensors
     ├─ tokenizer.json
     └─ tokenizer_config.json

3. 실행
- .\KOGL_Inference.exe

브라우저
http://127.0.0.1:3410

4. 설정 저장 파일
app_data\kogl_ui_settings.json

5. 엔진 목록 파일
app_data\kogl_engines.json

6. 참고
- auto_detect_form=true 이면 입력 문서의 체크박스 패턴을 보고 구형/신형 계약서 자동 선택
