let engines = [];
let settings = {};
let selectedFiles = [];
let currentFileIndex = -1;

const fileInput = document.getElementById("fileInput");
const fileList = document.getElementById("fileList");
const sourceText = document.getElementById("sourceText");
const predictBtn = document.getElementById("predictBtn");
const predictedType = document.getElementById("predictedType");
const detectedFormType = document.getElementById("detectedFormType");
const currentFileName = document.getElementById("currentFileName");
const selectedEngineName = document.getElementById("selectedEngineName");
const selectedEnginePath = document.getElementById("selectedEnginePath");
const selectedEngineDescription = document.getElementById("selectedEngineDescription");
const resolvedEngineName = document.getElementById("resolvedEngineName");
const resolvedEngineName2 = document.getElementById("resolvedEngineName2");
const thresholdInfo = document.getElementById("thresholdInfo");
const evidenceList = document.getElementById("evidenceList");
const progressBarFill = document.getElementById("progressBarFill");
const progressText = document.getElementById("progressText");

const settingsBtn = document.getElementById("settingsBtn");
const settingsModal = document.getElementById("settingsModal");
const closeSettingsBtn = document.getElementById("closeSettingsBtn");
const saveSettingsBtn = document.getElementById("saveSettingsBtn");
const reloadSettingsBtn = document.getElementById("reloadSettingsBtn");
const settingsPathView = document.getElementById("settingsPathView");
const enginesPathView = document.getElementById("enginesPathView");
const currentSelectedEngineName = document.getElementById("currentSelectedEngineName");
const currentSelectedEnginePath = document.getElementById("currentSelectedEnginePath");

const engineRegistry = document.getElementById("engineRegistry");
const engineIdHidden = document.getElementById("engineIdHidden");
const engineNameInput = document.getElementById("engineNameInput");
const engineModelDirInput = document.getElementById("engineModelDirInput");
const engineFormTypeSelect = document.getElementById("engineFormTypeSelect");
const engineEnabledChk = document.getElementById("engineEnabledChk");
const engineDescriptionInput = document.getElementById("engineDescriptionInput");
const engineDetailDescription = document.getElementById("engineDetailDescription");
const saveEngineBtn = document.getElementById("saveEngineBtn");
const deleteEngineBtn = document.getElementById("deleteEngineBtn");
const newEngineBtn = document.getElementById("newEngineBtn");
const browseEngineDirBtn = document.getElementById("browseEngineDirBtn");

function setProgress(value, text) {
    progressBarFill.style.width = `${value}%`;
    progressText.textContent = text;
}

function getSelectedEngine() {
    return engines.find(e => e.id === settings.selected_engine_id) || null;
}

function syncCurrentEngineViews() {
    const eng = getSelectedEngine();
    selectedEngineName.textContent = eng ? eng.name : "-";
    selectedEnginePath.textContent = eng ? (eng.model_dir || "-") : "-";
    selectedEngineDescription.textContent = eng ? (eng.description || "-") : "-";
    currentSelectedEngineName.textContent = eng ? eng.name : "-";
    currentSelectedEnginePath.textContent = eng ? (eng.model_dir || "-") : "-";
}

function renderEngineRegistry() {
    engineRegistry.innerHTML = "";
    engines.forEach(engine => {
        const card = document.createElement("button");
        card.type = "button";
        const selectedClass = settings.selected_engine_id === engine.id ? " selected" : "";
        const activeClass = engineIdHidden.value === engine.id ? " active" : "";
        card.className = "engine-card" + selectedClass + activeClass;
        card.innerHTML = `
            <div class="engine-card-title-row">
                <div class="engine-card-title">${engine.name}</div>
                <div class="engine-badges">
                    <span class="badge ${engine.valid ? "ok" : "bad"}">${engine.valid ? "정상" : "경로 오류"}</span>
                    <span class="badge neutral">${engine.form_type}</span>
                    ${settings.selected_engine_id === engine.id ? '<span class="badge selected">현재 사용</span>' : ''}
                </div>
            </div>
            <div class="engine-card-path">${engine.model_dir || "-"}</div>
            <div class="engine-card-desc">${engine.description || "-"}</div>
        `;
        card.onclick = () => selectEngineRecord(engine.id);
        engineRegistry.appendChild(card);
    });
}

function resetEngineForm() {
    engineIdHidden.value = "";
    engineNameInput.value = "";
    engineModelDirInput.value = "";
    engineFormTypeSelect.value = "통합";
    engineEnabledChk.checked = true;
    engineDescriptionInput.value = "";
    engineDetailDescription.textContent = "-";
    renderEngineRegistry();
}

function selectEngineRecord(engineId) {
    const engine = engines.find(e => e.id === engineId);
    if (!engine) return;
    engineIdHidden.value = engine.id;
    engineNameInput.value = engine.name || "";
    engineModelDirInput.value = engine.model_dir || "";
    engineFormTypeSelect.value = engine.form_type || "통합";
    engineEnabledChk.checked = engine.enabled !== false;
    engineDescriptionInput.value = engine.description || "";
    engineDetailDescription.textContent = engine.description || "-";
    renderEngineRegistry();
}

async function loadEngines() {
    const res = await fetch("/api/engines");
    const data = await res.json();
    engines = data.engines || [];
    enginesPathView.textContent = data.saved_path || "app_data/kogl_engines.json";
    renderEngineRegistry();
}

async function loadSettings() {
    const res = await fetch("/api/settings");
    const data = await res.json();
    settings = data.settings || {};
    settingsPathView.textContent = data.saved_path || "app_data/kogl_ui_settings.json";
    syncCurrentEngineViews();
    renderEngineRegistry();
    if (engineIdHidden.value) {
        selectEngineRecord(engineIdHidden.value);
    } else if (settings.selected_engine_id) {
        selectEngineRecord(settings.selected_engine_id);
    }
}

function openSettings() { settingsModal.classList.remove("hidden"); }
function closeSettings() { settingsModal.classList.add("hidden"); }

async function saveSelectedEngine() {
    const targetId = engineIdHidden.value || settings.selected_engine_id;
    if (!targetId) {
        alert("현재 엔진으로 지정할 엔진을 먼저 선택해 주세요.");
        return;
    }
    const res = await fetch("/api/settings", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ selected_engine_id: targetId })
    });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "현재 엔진 저장 중 오류가 발생했습니다.");
        return;
    }
    settings = data.settings || {};
    settingsPathView.textContent = data.saved_path || settingsPathView.textContent;
    syncCurrentEngineViews();
    renderEngineRegistry();
    selectEngineRecord(targetId);
    alert("현재 사용할 엔진이 저장되었습니다.");
}

async function browseEngineDir() {
    const res = await fetch("/api/select-model-dir", { method: "POST" });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "폴더 선택 창을 열지 못했습니다.");
        return;
    }
    if (data.cancelled) return;
    engineModelDirInput.value = data.selected_dir || "";
    if (!engineNameInput.value.trim()) {
        const parts = (data.selected_dir || "").split(/[/\\]/).filter(Boolean);
        if (parts.length >= 2) {
            engineNameInput.value = parts[parts.length - 2];
        } else if (parts.length >= 1) {
            engineNameInput.value = parts[parts.length - 1];
        }
    }
}

async function saveEngine() {
    const payload = {
        id: engineIdHidden.value || null,
        name: engineNameInput.value.trim() || null,
        model_dir: engineModelDirInput.value.trim(),
        form_type: engineFormTypeSelect.value,
        description: engineDescriptionInput.value.trim() || null,
        enabled: engineEnabledChk.checked,
    };
    const res = await fetch("/api/engines", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "엔진 저장 중 오류가 발생했습니다.");
        return;
    }
    engines = data.engines || [];
    enginesPathView.textContent = data.saved_path || enginesPathView.textContent;
    renderEngineRegistry();
    selectEngineRecord(data.engine.id);
    alert("엔진이 저장되었습니다.");
}

async function deleteEngine() {
    const engineId = engineIdHidden.value;
    if (!engineId) {
        alert("삭제할 엔진을 먼저 선택해 주세요.");
        return;
    }
    const engine = engines.find(e => e.id === engineId);
    if (!engine) return;
    if (!confirm(`엔진 '${engine.name}'을(를) 삭제하시겠습니까?`)) return;

    const res = await fetch(`/api/engines/${encodeURIComponent(engineId)}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "엔진 삭제 중 오류가 발생했습니다.");
        return;
    }
    engines = data.engines || [];
    settings = data.settings || settings;
    renderEngineRegistry();
    syncCurrentEngineViews();
    resetEngineForm();
    if (settings.selected_engine_id) {
        selectEngineRecord(settings.selected_engine_id);
    }
    alert("엔진이 삭제되었습니다.");
}

function renderFileList() {
    fileList.innerHTML = "";
    selectedFiles.forEach((fileObj, idx) => {
        const li = document.createElement("li");
        li.className = "file-item" + (idx === currentFileIndex ? " active" : "");
        li.textContent = fileObj.name;
        li.onclick = () => selectFile(idx);
        fileList.appendChild(li);
    });
}

function selectFile(index) {
    currentFileIndex = index;
    const item = selectedFiles[index];
    sourceText.value = item ? item.text : "";
    currentFileName.textContent = item ? item.name : "없음";
    renderFileList();
}

async function readFiles(files) {
    selectedFiles = [];
    const allowedExts = [".txt", ".ocr"];

    for (const file of files) {
        const lowerName = (file.name || "").toLowerCase();
        const isAllowed = allowedExts.some(ext => lowerName.endsWith(ext));
        if (!isAllowed) {
            alert(`허용되지 않은 파일 형식입니다: ${file.name}\n허용 확장자: ${allowedExts.join(", ")}`);
            continue;
        }

        const text = await file.text();
        selectedFiles.push({ name: file.name, text: text });
    }

    currentFileIndex = selectedFiles.length > 0 ? 0 : -1;
    renderFileList();
    selectFile(currentFileIndex);
}

function updateScores(probabilities, predicted) {
    document.getElementById("score1").textContent = (probabilities["유형1"] || 0).toFixed(4);
    document.getElementById("score2").textContent = (probabilities["유형2"] || 0).toFixed(4);
    document.getElementById("score3").textContent = (probabilities["유형3"] || 0).toFixed(4);
    document.getElementById("score4").textContent = (probabilities["유형4"] || 0).toFixed(4);
    document.querySelectorAll(".score-box").forEach(box => box.classList.remove("active"));
    const active = document.querySelector(`.score-box[data-type="${predicted}"]`);
    if (active) active.classList.add("active");
}

function renderEvidence(items) {
    evidenceList.innerHTML = "";
    (items || []).forEach(row => {
        const li = document.createElement("li");
        li.innerHTML = `${row.sentence} <span class="evidence-score">(${row.best_type} / ${row.score.toFixed(4)})</span>`;
        evidenceList.appendChild(li);
    });
}

async function predictCurrent() {
    if (currentFileIndex < 0 || !selectedFiles[currentFileIndex]) {
        alert("계약서 파일을 먼저 선택해 주세요.");
        return;
    }
    const current = selectedFiles[currentFileIndex];
    setProgress(10, "전처리 준비 중");
    const payload = { file_name: current.name, text: current.text };

    setProgress(40, "모델 추론 중");
    const res = await fetch("/api/predict", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) {
        setProgress(0, "오류");
        alert(data.detail || "추정 중 오류가 발생했습니다.");
        return;
    }

    setProgress(80, "결과 정리 중");
    predictedType.textContent = data.predicted_display;
    detectedFormType.textContent = data.detected_form_type;
    resolvedEngineName.textContent = data.resolved_engine_name;
    resolvedEngineName2.textContent = data.resolved_engine_name;
    thresholdInfo.textContent = `추정 ${data.settings_used.prediction_threshold} / 근거 ${data.settings_used.evidence_threshold}`;
    updateScores(data.probabilities, data.predicted_type);
    renderEvidence(data.evidence_sentences);
    setProgress(100, "완료");
}

fileInput.addEventListener("change", async (e) => {
    await readFiles(Array.from(e.target.files || []));
});
predictBtn.addEventListener("click", predictCurrent);
settingsBtn.addEventListener("click", openSettings);
closeSettingsBtn.addEventListener("click", closeSettings);
saveSettingsBtn.addEventListener("click", saveSelectedEngine);
reloadSettingsBtn.addEventListener("click", async () => {
    await loadEngines();
    await loadSettings();
});
saveEngineBtn.addEventListener("click", saveEngine);
deleteEngineBtn.addEventListener("click", deleteEngine);
newEngineBtn.addEventListener("click", resetEngineForm);
browseEngineDirBtn.addEventListener("click", browseEngineDir);

(async function init() {
    setProgress(0, "대기");
    await loadEngines();
    await loadSettings();
})();
