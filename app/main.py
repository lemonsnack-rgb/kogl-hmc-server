# -*- coding: utf-8 -*-
import json
import os
import re
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import torch
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer

BASE_DIR = Path(__file__).resolve().parent.parent
APP_DATA_DIR = BASE_DIR / "app_data"
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)

SETTINGS_PATH = APP_DATA_DIR / "kogl_ui_settings.json"
ENGINES_PATH = APP_DATA_DIR / "kogl_engines.json"

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
DEFAULT_MAX_LENGTH = int(os.getenv("KOGL_MAX_LENGTH", "512"))
MAX_EVIDENCE_SENTENCES = 10

DEFAULT_ENGINES = [
    {
        "id": "kogl_integrated",
        "name": "KOGL 통합 엔진",
        "model_dir": r"D:\\kogl2026\\output\\best_model",
        "form_type": "통합",
        "description": "통합 학습 데이터로 학습된 기본 엔진입니다. 신형/구형 계약서를 하나의 모델로 처리할 때 사용합니다.",
        "enabled": True,
    }
]

DEFAULT_SETTINGS = {
    "selected_engine_id": "kogl_integrated",
    "auto_detect_form": True,
    "prediction_threshold": 0.55,
    "evidence_threshold": 0.30,
    "max_evidence_sentences": 10,
    "strip_article_titles": True,
    "normalize_whitespace": True,
    "remove_page_artifacts": True,
    "max_length": 512,
}

ID2LABEL = {0: "유형1", 1: "유형2", 2: "유형3", 3: "유형4"}
LABEL_DESC = {
    "유형1": "출처표시 + 상업허용 + 변경허용",
    "유형2": "출처표시 + 비영리 + 변경허용",
    "유형3": "출처표시 + 상업허용 + 변경금지",
    "유형4": "출처표시 + 비영리 + 변경금지",
}

MODEL_CACHE: Dict[str, Tuple[object, object]] = {}


def read_json(path: Path, default_value):
    if not path.exists():
        return default_value
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default_value


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8-sig")


def ensure_files():
    if not ENGINES_PATH.exists():
        write_json(ENGINES_PATH, DEFAULT_ENGINES)
    if not SETTINGS_PATH.exists():
        write_json(SETTINGS_PATH, DEFAULT_SETTINGS)


ensure_files()


def engine_description_auto(name: str, form_type: str, model_dir: str) -> str:
    folder_name = Path(model_dir).name if model_dir else "best_model"
    return f"{name} 엔진입니다. 계약서 형식은 {form_type} 기준이며, 모델 폴더는 {folder_name}입니다."


def _select_model_dir_windows_forms() -> Optional[str]:
    import subprocess

    ps_script = r'''
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.Description = "학습모델 폴더 선택"
$dialog.ShowNewFolderButton = $false
$dialog.UseDescriptionForTitle = $true
$result = $dialog.ShowDialog()
if ($result -eq [System.Windows.Forms.DialogResult]::OK) {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    Write-Output $dialog.SelectedPath
}
'''
    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
        capture_output=True,
        text=False,
        creationflags=creationflags,
    )

    if proc.returncode != 0:
        stderr = (proc.stderr or b"").decode("cp949", errors="replace").strip()
        raise RuntimeError(stderr or "PowerShell 폴더 선택 창 실행 실패")

    stdout_bytes = proc.stdout or b""

    try:
        selected = stdout_bytes.decode("utf-8").strip()
    except UnicodeDecodeError:
        selected = stdout_bytes.decode("cp949", errors="replace").strip()

    return selected or None


def _select_model_dir_tkinter() -> Optional[str]:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as e:
        raise RuntimeError(f"tkinter를 사용할 수 없습니다: {e}")

    root = None
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askdirectory(title="학습모델 폴더 선택", mustexist=True)
        return selected or None
    finally:
        if root is not None:
            try:
                root.destroy()
            except Exception:
                pass


def select_model_dir_native() -> Optional[str]:
    errors = []

    if os.name == "nt":
        try:
            return _select_model_dir_windows_forms()
        except Exception as e:
            errors.append(f"PowerShell 방식 실패: {e}")

    try:
        return _select_model_dir_tkinter()
    except Exception as e:
        errors.append(f"tkinter 방식 실패: {e}")

    raise RuntimeError(" / ".join(errors) or "폴더 선택 대화상자를 열 수 없습니다.")


def normalize_engine_row(eng: Dict) -> Optional[Dict]:
    if not isinstance(eng, dict):
        return None
    eng_id = str(eng.get("id", "")).strip()
    name = str(eng.get("name", "")).strip()
    if not eng_id or not name:
        return None
    model_dir = str(eng.get("model_dir", "")).strip()
    form_type = str(eng.get("form_type", "통합")).strip() or "통합"
    description = str(eng.get("description", "")).strip() or engine_description_auto(name, form_type, model_dir)
    return {
        "id": eng_id,
        "name": name,
        "model_dir": model_dir,
        "form_type": form_type,
        "description": description,
        "enabled": bool(eng.get("enabled", True)),
    }


def get_engines() -> List[Dict]:
    raw = read_json(ENGINES_PATH, DEFAULT_ENGINES)
    if not isinstance(raw, list):
        raw = DEFAULT_ENGINES
    engines = []
    for eng in raw:
        row = normalize_engine_row(eng)
        if row:
            engines.append(row)
    if not engines:
        engines = [normalize_engine_row(DEFAULT_ENGINES[0])]
        write_json(ENGINES_PATH, engines)
    return engines


def save_engines(engines: List[Dict]) -> List[Dict]:
    normalized = [normalize_engine_row(e) for e in engines]
    normalized = [e for e in normalized if e]
    write_json(ENGINES_PATH, normalized)
    return normalized


def get_settings() -> Dict:
    saved = read_json(SETTINGS_PATH, DEFAULT_SETTINGS)
    merged = DEFAULT_SETTINGS.copy()
    if isinstance(saved, dict):
        merged.update(saved)
    enabled_ids = [e["id"] for e in get_engines() if e.get("enabled", True)]
    if merged.get("selected_engine_id") not in enabled_ids:
        merged["selected_engine_id"] = enabled_ids[0] if enabled_ids else ""
        write_json(SETTINGS_PATH, merged)
    return merged


def get_selected_engine() -> Optional[Dict]:
    settings = get_settings()
    return find_engine(settings.get("selected_engine_id", ""))


def save_settings(new_settings: Dict) -> Dict:
    current = get_settings()
    current.update(new_settings)
    enabled_ids = [e["id"] for e in get_engines() if e.get("enabled", True)]
    if current.get("selected_engine_id") not in enabled_ids:
        current["selected_engine_id"] = enabled_ids[0] if enabled_ids else ""
    write_json(SETTINGS_PATH, current)
    return current


def find_engine(engine_id: str) -> Optional[Dict]:
    for eng in get_engines():
        if eng["id"] == engine_id:
            return eng
    return None


def slugify_engine_id(value: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z가-힣_-]+", "_", str(value or "").strip())
    s = s.strip("_").lower()
    return s or "engine"


def make_unique_engine_id(base_value: str, keep_id: Optional[str] = None) -> str:
    existing = {e["id"] for e in get_engines() if e["id"] != keep_id}
    base = slugify_engine_id(base_value)
    if base not in existing:
        return base
    idx = 2
    while f"{base}_{idx}" in existing:
        idx += 1
    return f"{base}_{idx}"


def validate_model_dir(model_dir: str) -> Tuple[bool, List[str]]:
    required = ["config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json"]
    missing = []
    p = Path(model_dir)
    if not p.exists() or not p.is_dir():
        return False, ["모델 폴더가 존재하지 않습니다."]
    for name in required:
        if not (p / name).exists():
            missing.append(name)
    return len(missing) == 0, missing


def engine_public_row(eng: Dict) -> Dict:
    row = normalize_engine_row(eng)
    ok, missing = validate_model_dir(row["model_dir"])
    row["valid"] = ok
    row["missing"] = missing
    return row


def upsert_engine(payload: Dict) -> Dict:
    current_id = str(payload.get("id") or "").strip()
    model_dir = str(payload.get("model_dir") or "").strip()
    name = str(payload.get("name") or "").strip()
    form_type = str(payload.get("form_type") or "통합").strip() or "통합"
    description = str(payload.get("description") or "").strip()
    enabled = bool(payload.get("enabled", True))

    if not model_dir:
        raise ValueError("모델 폴더 경로를 입력해 주세요.")
    ok, missing = validate_model_dir(model_dir)
    if not ok:
        raise ValueError(f"모델 폴더가 올바르지 않습니다. 누락: {', '.join(missing)}")
    if not name:
        name = Path(model_dir).parent.name or Path(model_dir).name or "KOGL 엔진"
    if not description:
        description = engine_description_auto(name, form_type, model_dir)

    target_id = current_id if find_engine(current_id) else make_unique_engine_id(name or model_dir)
    row = {
        "id": target_id,
        "name": name,
        "model_dir": model_dir,
        "form_type": form_type,
        "description": description,
        "enabled": enabled,
    }

    engines = get_engines()
    updated = False
    for i, eng in enumerate(engines):
        if eng["id"] == target_id:
            engines[i] = row
            updated = True
            break
    if not updated:
        engines.append(row)
    save_engines(engines)
    MODEL_CACHE.pop(target_id, None)
    return row


def remove_engine(engine_id: str) -> Dict:
    found = find_engine(engine_id)
    if not found:
        raise ValueError("삭제할 엔진을 찾을 수 없습니다.")
    engines = [e for e in get_engines() if e["id"] != engine_id]
    if not engines:
        raise ValueError("엔진은 최소 1개 이상 유지해야 합니다.")
    save_engines(engines)
    MODEL_CACHE.pop(engine_id, None)
    settings = get_settings()
    if settings.get("selected_engine_id") == engine_id:
        enabled_ids = [e["id"] for e in engines if e.get("enabled", True)]
        next_id = enabled_ids[0] if enabled_ids else engines[0]["id"]
        save_settings({"selected_engine_id": next_id})
    return found


def unify_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


ARTICLE_TITLE_PATTERNS = [
    r"^\s*제\s*\d+\s*조\s*\([^)]+\)\s*$",
    r"^\s*제\s*\d+\s*조\s*\[[^\]]+\]\s*$",
    r"^\s*제\s*\d+\s*조\s*[-–—].*?[-–—]\s*$",
]
PAGE_ARTIFACT_PATTERNS = [
    r"^\s*-\s*\d+\s*-\s*$",
    r"^\s*\d+\s*/\s*\d+\s*$",
    r"^\s*page\s*\d+\s*$",
    r"^\s*쪽\s*\d+\s*$",
]


def strip_article_titles(text: str) -> str:
    s = unify_newlines(text)
    for pattern in ARTICLE_TITLE_PATTERNS:
        s = re.sub(pattern, "", s, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def remove_page_artifacts(text: str) -> str:
    s = unify_newlines(text)
    for pattern in PAGE_ARTIFACT_PATTERNS:
        s = re.sub(pattern, "", s, flags=re.MULTILINE | re.IGNORECASE)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def normalize_whitespace(text: str) -> str:
    s = unify_newlines(text)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n[ \t]+", "\n", s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def preprocess_contract_text(text: str, options: Dict) -> str:
    s = unify_newlines(text or "")
    if options.get("remove_page_artifacts", True):
        s = remove_page_artifacts(s)
    if options.get("strip_article_titles", True):
        s = strip_article_titles(s)
    if options.get("normalize_whitespace", True):
        s = normalize_whitespace(s)
    return s


def detect_form_type(text: str) -> str:
    checkbox_count = len(re.findall(r"[□■☑☐▣○◇✓✔]", text))
    rights_keywords = ["복제권", "공연권", "공중송신권", "전시권", "배포권", "대여권", "2차적저작물작성권"]
    rights_count = sum(1 for k in rights_keywords if k in text)
    if checkbox_count >= 3 and rights_count >= 3:
        return "신형"
    return "구형"


def split_sentences(text: str) -> List[str]:
    s = unify_newlines(text)
    parts = re.split(r"\n+|(?<=[\.\?\!])\s+|(?<=다)\s+", s)
    return [p.strip() for p in parts if p.strip()]


def load_engine_model(engine: Dict):
    engine_id = engine["id"]
    if engine_id in MODEL_CACHE:
        return MODEL_CACHE[engine_id]
    ok, missing = validate_model_dir(engine["model_dir"])
    if not ok:
        raise RuntimeError(f"엔진 로드 실패: {engine['name']} / 누락: {', '.join(missing)}")
    tokenizer = AutoTokenizer.from_pretrained(engine["model_dir"])
    config = AutoConfig.from_pretrained(engine["model_dir"])
    model = AutoModelForSequenceClassification.from_pretrained(engine["model_dir"], config=config)
    model.to(DEVICE)
    model.eval()
    MODEL_CACHE[engine_id] = (tokenizer, model)
    return tokenizer, model


@torch.no_grad()
def predict_probs(tokenizer, model, text: str, max_length: int) -> Dict[str, float]:
    encoded = tokenizer(text, truncation=True, padding=True, max_length=max_length, return_tensors="pt")
    encoded = {k: v.to(DEVICE) for k, v in encoded.items()}
    outputs = model(**encoded)
    probs = torch.softmax(outputs.logits, dim=-1)[0].detach().cpu().tolist()
    return {ID2LABEL[i]: round(float(p), 6) for i, p in enumerate(probs)}


def sentence_evidence(tokenizer, model, sentences: List[str], settings: Dict) -> List[Dict]:
    evidence_threshold = float(settings["evidence_threshold"])
    max_count = min(int(settings["max_evidence_sentences"]), MAX_EVIDENCE_SENTENCES)
    max_length = int(settings.get("max_length", DEFAULT_MAX_LENGTH))
    rows = []
    for sent in sentences:
        if len(sent) < 8:
            continue
        probs = predict_probs(tokenizer, model, sent, max_length)
        best_type = max(probs, key=probs.get)
        best_score = probs[best_type]
        if best_score >= evidence_threshold:
            rows.append({"sentence": sent, "best_type": best_type, "score": round(best_score, 6)})
    rows.sort(key=lambda x: x["score"], reverse=True)
    return rows[:max_count]


class SettingsSaveRequest(BaseModel):
    selected_engine_id: str


class EngineUpsertRequest(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    model_dir: str
    form_type: str = "통합"
    description: Optional[str] = None
    enabled: bool = True


class PredictRequest(BaseModel):
    engine_id: Optional[str] = None
    text: str
    file_name: str = ""
    strip_article_titles: Optional[bool] = None
    normalize_whitespace: Optional[bool] = None
    remove_page_artifacts: Optional[bool] = None
    prediction_threshold: Optional[float] = None
    evidence_threshold: Optional[float] = None
    max_evidence_sentences: Optional[int] = None
    auto_detect_form: Optional[bool] = None
    max_length: Optional[int] = None


app = FastAPI(title="KOGL 추정 웹서비스", version="3.2.0")

# CORS 허용 (Vercel 프론트엔드에서 호출 가능하도록)
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "title": "KOGL 추정 웹서비스"})


@app.get("/api/engines")
def api_engines():
    results = [engine_public_row(eng) for eng in get_engines()]
    return {
        "ok": True,
        "selected_engine_id": get_settings().get("selected_engine_id", ""),
        "engines": results,
        "saved_path": str(ENGINES_PATH),
    }


@app.post("/api/engines")
def api_save_engine(req: EngineUpsertRequest):
    try:
        saved = upsert_engine(req.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    row = engine_public_row(saved)
    return {
        "ok": True,
        "engine": row,
        "engines": api_engines()["engines"],
        "saved_path": str(ENGINES_PATH),
    }


@app.delete("/api/engines/{engine_id}")
def api_delete_engine(engine_id: str):
    try:
        deleted = remove_engine(engine_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "ok": True,
        "deleted": deleted,
        "engines": api_engines()["engines"],
        "settings": get_settings(),
        "saved_path": str(ENGINES_PATH),
    }


@app.get("/api/settings")
def api_settings():
    settings = get_settings()
    selected_engine = get_selected_engine()
    return {
        "ok": True,
        "settings": settings,
        "selected_engine": engine_public_row(selected_engine) if selected_engine else None,
        "saved_path": str(SETTINGS_PATH),
    }


@app.post("/api/settings")
def api_save_settings(req: SettingsSaveRequest):
    engine = find_engine(req.selected_engine_id)
    if not engine:
        raise HTTPException(status_code=400, detail="선택한 엔진을 찾을 수 없습니다.")
    saved = save_settings({"selected_engine_id": req.selected_engine_id})
    return {
        "ok": True,
        "settings": saved,
        "selected_engine": engine_public_row(engine),
        "saved_path": str(SETTINGS_PATH),
    }


@app.post("/api/select-model-dir")
def api_select_model_dir():
    try:
        selected = select_model_dir_native()
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=(
                "모델 폴더 선택 창을 열지 못했습니다. 서버가 GUI 환경인지 확인해 주세요. "
                f"상세: {e}"
            ),
        )
    return {"ok": True, "selected_dir": selected or "", "cancelled": not bool(selected)}


@app.post("/api/predict")
def api_predict(req: PredictRequest):
    settings = get_settings()
    effective = settings.copy()
    for k, v in req.model_dump().items():
        if v is not None and k in effective:
            effective[k] = v

    selected_engine_id = req.engine_id or effective["selected_engine_id"]
    selected_engine = find_engine(selected_engine_id)
    if not selected_engine:
        raise HTTPException(status_code=400, detail="엔진을 찾을 수 없습니다.")

    raw_text = req.text or ""
    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="텍스트가 비어 있습니다.")

    detected_form = detect_form_type(raw_text)
    resolved_engine = selected_engine
    if effective.get("auto_detect_form", True):
        if selected_engine.get("form_type") not in ("통합", "공용"):
            for eng in get_engines():
                if eng.get("enabled", True) and eng.get("form_type") == detected_form:
                    resolved_engine = eng
                    break

    ok, missing = validate_model_dir(resolved_engine["model_dir"])
    if not ok:
        raise HTTPException(status_code=500, detail=f"적용 엔진 모델 폴더가 올바르지 않습니다: {resolved_engine['model_dir']} / 누락: {', '.join(missing)}")

    preprocessed_text = preprocess_contract_text(raw_text, effective)
    if not preprocessed_text.strip():
        raise HTTPException(status_code=400, detail="전처리 후 텍스트가 비어 있습니다.")

    try:
        tokenizer, model = load_engine_model(resolved_engine)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    probs = predict_probs(tokenizer, model, preprocessed_text, int(effective.get("max_length", DEFAULT_MAX_LENGTH)))
    predicted_type = max(probs, key=probs.get)
    confidence = probs[predicted_type]
    threshold = float(effective["prediction_threshold"])
    predicted_display = predicted_type if confidence >= threshold else f"{predicted_type} (임계값 미달)"
    evidence = sentence_evidence(tokenizer, model, split_sentences(preprocessed_text), effective)

    return JSONResponse({
        "ok": True,
        "file_name": req.file_name,
        "device": DEVICE,
        "selected_engine_id": selected_engine_id,
        "selected_engine_name": selected_engine["name"],
        "resolved_engine_id": resolved_engine["id"],
        "resolved_engine_name": resolved_engine["name"],
        "resolved_model_dir": resolved_engine["model_dir"],
        "detected_form_type": detected_form,
        "preprocessed_text": preprocessed_text,
        "predicted_type": predicted_type,
        "predicted_display": predicted_display,
        "predicted_description": LABEL_DESC[predicted_type],
        "confidence": round(confidence, 6),
        "probabilities": probs,
        "evidence_sentences": evidence,
        "settings_used": effective,
        "settings_path": str(SETTINGS_PATH),
    })


@app.get("/api/health")
def api_health():
    states = []
    for eng in get_engines():
        ok, missing = validate_model_dir(eng["model_dir"])
        states.append({"id": eng["id"], "name": eng["name"], "valid": ok, "missing": missing})
    return {
        "ok": True,
        "device": DEVICE,
        "engines_path": str(ENGINES_PATH),
        "settings_path": str(SETTINGS_PATH),
        "engines": states,
    }
