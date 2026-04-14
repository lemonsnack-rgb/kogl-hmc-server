# -*- coding: utf-8 -*-
import json
import requests

BASE_URL = "http://127.0.0.1:3410"

def check_health():
    url = f"{BASE_URL}/api/health"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json()

def list_engines():
    url = f"{BASE_URL}/api/engines"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json()

def get_settings():
    url = f"{BASE_URL}/api/settings"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json()

def save_settings():
    url = f"{BASE_URL}/api/settings"
    payload = {
        "selected_engine_id": "kogl_integrated",
        "auto_detect_form": True,
        "prediction_threshold": 0.55,
        "evidence_threshold": 0.30,
        "max_evidence_sentences": 10,
        "strip_article_titles": True,
        "normalize_whitespace": True,
        "remove_page_artifacts": True,
        "max_length": 512
    }
    r = requests.post(url, json=payload, timeout=30)
    r.raise_for_status()
    return r.json()

def predict():
    url = f"{BASE_URL}/api/predict"
    payload = {
        "engine_id": "kogl_integrated",
        "file_name": "sample_contract.txt",
        "text": "제1조 (목적) 본 계약은 대상저작물의 이용 조건을 정한다. 대상저작물은 비영리 목적에 한하여 사용할 수 있다. 이용자는 출처를 표시하여야 한다. 수정, 편집 및 재구성은 허용된다.",
        "strip_article_titles": True,
        "normalize_whitespace": True,
        "remove_page_artifacts": True,
        "prediction_threshold": 0.55,
        "evidence_threshold": 0.30,
        "max_evidence_sentences": 10,
        "auto_detect_form": True,
        "max_length": 512
    }
    r = requests.post(url, json=payload, timeout=60)
    r.raise_for_status()
    return r.json()

if __name__ == "__main__":
    print("=== HEALTH ===")
    print(json.dumps(check_health(), ensure_ascii=False, indent=2))
    print()

    print("=== ENGINES ===")
    print(json.dumps(list_engines(), ensure_ascii=False, indent=2))
    print()

    print("=== SETTINGS ===")
    print(json.dumps(get_settings(), ensure_ascii=False, indent=2))
    print()

    print("=== PREDICT ===")
    result = predict()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print()

    print("최종 추정:", result.get("predicted_type"))
    print("신뢰도:", result.get("confidence"))
    print("근거 문장 수:", len(result.get("evidence_sentences", [])))
