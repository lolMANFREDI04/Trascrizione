# Trascrizione — App desktop di trascrizione audio — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** App desktop Windows (`.exe` + installer) per trascrivere audio in TXT con lingua e prompt configurabili, rielaborazione LLM opzionale, e gestione/download di modelli AI da Hugging Face con verifica hardware preventiva.

**Architecture:** Backend Python FastAPI (uvicorn in thread) che serve un frontend web (HTML/CSS/JS) dentro una finestra desktop `pywebview`. ASR via faster-whisper (CTranslate2), rielaborazione via llama-cpp-python (GGUF). Inferenza locale/offline; rete solo per download modelli. Un server HTTP locale rende le pagine testabili con Playwright.

**Tech Stack:** Python 3.11, FastAPI, uvicorn, pywebview, faster-whisper, ctranslate2, llama-cpp-python, huggingface_hub, psutil, nvidia-ml-py, pytest, PyInstaller, Inno Setup. Frontend: HTML/CSS/JS vanilla.

## Global Constraints

- **Piattaforma:** Windows 10/11 x64. Shell PowerShell per i comandi build; bash disponibile per script POSIX.
- **Python:** 3.11 (compatibilità wheel ctranslate2 / llama-cpp-python / pywebview).
- **Offline-first:** nessuna chiamata di rete in inferenza; rete solo in `core/hf_hub.py`.
- **Cartella dati utente:** `%LOCALAPPDATA%\Trascrizione\` (config `settings.json`, `prompts.json`, sottocartella `models\asr\` e `models\llm\`). Mai scrivere modelli nel bundle.
- **Server bind:** sempre `127.0.0.1` su porta libera (`bind :0`), mai esposto in rete.
- **Mock mode:** variabile `TRASCRIZIONE_MOCK=1` → ASR/LLM/HF sostituiti da stub deterministici. Tutti i test Playwright girano in mock mode.
- **Output:** solo TXT. Un file audio alla volta.
- **Lingua UI:** italiano.
- **Naming modelli:** id interno = `repo_id` HF normalizzato (`/` → `__`).

---

## File Structure

```
Trascrizione/
├─ trascrizione/                  # package backend
│  ├─ __init__.py
│  ├─ config.py                   # percorsi, costanti, flag mock, porta
│  ├─ core/
│  │  ├─ storage.py               # settings + prompts (JSON)
│  │  ├─ hardware.py              # probe CPU/RAM/GPU/VRAM + assess verdetto
│  │  ├─ audio.py                 # validazione formati audio
│  │  ├─ models.py                # registry: catalogo + installati + delete
│  │  ├─ hf_hub.py                # search/size/download HF (mockable)
│  │  ├─ asr.py                   # faster-whisper wrapper (mockable)
│  │  └─ llm.py                   # llama-cpp-python wrapper (mockable)
│  ├─ app/
│  │  ├─ server.py                # FastAPI app + route + SSE
│  │  ├─ jobs.py                  # registro job async + code progress
│  │  └─ main.py                  # entry: uvicorn thread + pywebview window
│  └─ web/                        # frontend statico servito da FastAPI
│     ├─ index.html               # shell + pagina trascrizione
│     ├─ settings.html            # pagina impostazioni
│     ├─ css/styles.css           # design system + layout
│     ├─ js/api.js                # client REST + SSE
│     ├─ js/transcribe.js         # logica pagina trascrizione
│     └─ js/settings.js           # logica pagina impostazioni
├─ tests/
│  ├─ conftest.py                 # fixture: app mock, tmp data dir
│  ├─ test_storage.py
│  ├─ test_hardware.py
│  ├─ test_audio.py
│  ├─ test_models.py
│  ├─ test_hf_hub.py
│  ├─ test_api.py                 # TestClient FastAPI (mock)
│  └─ e2e/                        # Playwright (mock backend)
│     └─ test_pages.spec.*        # screenshot + layout checks
├─ scripts/
│  ├─ run_dev.ps1                 # avvia server mock per test
│  └─ build.ps1                   # PyInstaller
├─ packaging/
│  ├─ trascrizione.spec           # PyInstaller spec
│  └─ installer.iss               # Inno Setup
├─ requirements.txt
├─ requirements-dev.txt
├─ pytest.ini
└─ README.md
```

---

## Phase 0 — Scaffold

### Task 0: Project scaffold, deps, config, mock flag

**Files:**
- Create: `requirements.txt`, `requirements-dev.txt`, `pytest.ini`, `trascrizione/__init__.py`, `trascrizione/config.py`, `trascrizione/core/__init__.py`, `trascrizione/app/__init__.py`, `tests/conftest.py`, `README.md`, `scripts/run_dev.ps1`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `config.DATA_DIR`, `config.MODELS_DIR`, `config.SETTINGS_PATH`, `config.PROMPTS_PATH`, `config.MOCK: bool`, `config.SUPPORTED_AUDIO_EXT: set[str]`, `config.ensure_dirs()`.

- [ ] **Step 1: Write `requirements.txt`**
```
fastapi==0.115.*
uvicorn[standard]==0.32.*
pywebview==5.*
faster-whisper==1.0.*
llama-cpp-python==0.3.*
huggingface_hub==0.26.*
psutil==6.*
nvidia-ml-py==12.*
```

- [ ] **Step 2: Write `requirements-dev.txt`**
```
-r requirements.txt
pytest==8.*
httpx==0.27.*
playwright==1.*
```

- [ ] **Step 3: Write the failing test** `tests/test_config.py`
```python
import os, importlib

def test_mock_flag_reads_env(monkeypatch):
    monkeypatch.setenv("TRASCRIZIONE_MOCK", "1")
    import trascrizione.config as cfg
    importlib.reload(cfg)
    assert cfg.MOCK is True

def test_supported_ext_includes_common(monkeypatch):
    import trascrizione.config as cfg
    importlib.reload(cfg)
    assert {".mp3", ".wav", ".m4a", ".flac", ".ogg"} <= cfg.SUPPORTED_AUDIO_EXT
```

- [ ] **Step 4: Run test, verify it fails** — `pytest tests/test_config.py -v` → FAIL (module/attrs missing)

- [ ] **Step 5: Implement `trascrizione/config.py`**
```python
import os
from pathlib import Path

MOCK = os.getenv("TRASCRIZIONE_MOCK", "0") == "1"

DATA_DIR = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "Trascrizione"
MODELS_DIR = DATA_DIR / "models"
ASR_DIR = MODELS_DIR / "asr"
LLM_DIR = MODELS_DIR / "llm"
SETTINGS_PATH = DATA_DIR / "settings.json"
PROMPTS_PATH = DATA_DIR / "prompts.json"

SUPPORTED_AUDIO_EXT = {
    ".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus",
    ".aac", ".wma", ".mp4", ".webm", ".mkv",
}

def ensure_dirs() -> None:
    for d in (DATA_DIR, MODELS_DIR, ASR_DIR, LLM_DIR):
        d.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 6: Run test, verify pass** — `pytest tests/test_config.py -v` → PASS

- [ ] **Step 7: Write `pytest.ini`**
```ini
[pytest]
testpaths = tests
addopts = -q
```

- [ ] **Step 8: Write `scripts/run_dev.ps1`** (avvia server mock per test Playwright)
```powershell
$env:TRASCRIZIONE_MOCK = "1"
python -m uvicorn trascrizione.app.server:create_app --factory --host 127.0.0.1 --port 8765
```

- [ ] **Step 9: Empty `__init__.py` files + minimal `README.md` + `tests/conftest.py` placeholder fixtures (tmp data dir)**
```python
# tests/conftest.py
import importlib, pytest

@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    import trascrizione.config as cfg
    importlib.reload(cfg)
    cfg.ensure_dirs()
    return cfg.DATA_DIR
```

- [ ] **Step 10: Commit** — `feat: project scaffold, config, mock flag`

---

## Phase 1 — Backend core

### Task 1: Storage (settings + prompts)

**Files:** Create `trascrizione/core/storage.py`; Test `tests/test_storage.py`

**Interfaces:**
- Consumes: `config.SETTINGS_PATH`, `config.PROMPTS_PATH`, `config.ensure_dirs`.
- Produces:
  - `get_settings() -> dict` (default: `{"theme":"dark","default_language":"auto","default_asr_model":None,"default_llm_model":None}`)
  - `update_settings(patch: dict) -> dict`
  - `list_prompts(kind: str) -> list[dict]` (`kind` in `"asr"|"rework"`; item `{"id","kind","name","text"}`)
  - `save_prompt(kind, name, text, id=None) -> dict` (crea o aggiorna; id = slug+counter)
  - `delete_prompt(id) -> None`

- [ ] **Step 1: Failing test** `tests/test_storage.py`
```python
def test_settings_roundtrip(data_dir):
    from trascrizione.core import storage
    s = storage.get_settings()
    assert s["theme"] == "dark"
    storage.update_settings({"theme": "light"})
    assert storage.get_settings()["theme"] == "light"

def test_prompts_crud(data_dir):
    from trascrizione.core import storage
    p = storage.save_prompt("asr", "Medico", "Termini: paziente, anamnesi")
    assert p["id"] and p["kind"] == "asr"
    assert len(storage.list_prompts("asr")) == 1
    storage.save_prompt("asr", "Medico", "Aggiornato", id=p["id"])
    assert storage.list_prompts("asr")[0]["text"] == "Aggiornato"
    storage.delete_prompt(p["id"])
    assert storage.list_prompts("asr") == []
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Implement `storage.py`** — JSON read/write helpers, defaults merge, slug id generation (`re.sub` non-alnum → `-`, append `-N` on collision).

- [ ] **Step 4: Run, verify pass.**

- [ ] **Step 5: Commit** — `feat: settings and prompt storage`

---

### Task 2: Hardware probe + assess

**Files:** Create `trascrizione/core/hardware.py`; Test `tests/test_hardware.py`

**Interfaces:**
- Produces:
  - `probe() -> dict`: `{"cpu":{"name","cores"},"ram_total_gb","ram_avail_gb","gpus":[{"name","vram_total_gb","vram_free_gb"}],"cuda":bool}`
  - `estimate_requirement(size_bytes: int, kind: str) -> float` (GB richiesti: gguf ×1.1+0.5; asr ×1.2+1.0)
  - `assess(size_bytes: int, kind: str, hw: dict) -> dict`: `{"verdict":"ok|tight|insufficient","device":"gpu|cpu|none","required_gb","headroom_gb","message"}`

- [ ] **Step 1: Failing test** `tests/test_hardware.py`
```python
def test_assess_gpu_ok():
    from trascrizione.core import hardware
    hw = {"ram_total_gb":16,"ram_avail_gb":12,"gpus":[{"name":"RTX","vram_total_gb":12,"vram_free_gb":11}],"cuda":True}
    r = hardware.assess(2_000_000_000, "asr", hw)
    assert r["verdict"] == "ok" and r["device"] == "gpu"

def test_assess_insufficient():
    from trascrizione.core import hardware
    hw = {"ram_total_gb":4,"ram_avail_gb":2,"gpus":[],"cuda":False}
    r = hardware.assess(8_000_000_000, "llm", hw)
    assert r["verdict"] == "insufficient" and r["device"] == "none"

def test_probe_shape():
    from trascrizione.core import hardware
    hw = hardware.probe()
    assert "ram_total_gb" in hw and "gpus" in hw and isinstance(hw["cuda"], bool)
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Implement `hardware.py`** — `psutil.virtual_memory()`, `psutil.cpu_count()`, `platform.processor()`; GPU via `pynvml` (try/except → empty list if no NVIDIA); `assess` applies the verdict rules from spec §3 (gpu if vram_free ≥ req×1.2 → ok; else cpu if ram_avail ≥ req×1.2 → ok, ram_avail ≥ req → tight; else insufficient). Italian `message`.

- [ ] **Step 4: Run, verify pass.**

- [ ] **Step 5: Commit** — `feat: hardware probe and model assessment`

---

### Task 3: Audio validation

**Files:** Create `trascrizione/core/audio.py`; Test `tests/test_audio.py`

**Interfaces:**
- Produces: `validate(path: str) -> dict` (`{"ok":bool,"ext","error"}`), `SUPPORTED = config.SUPPORTED_AUDIO_EXT`.

- [ ] **Step 1: Failing test**
```python
def test_validate_ok(tmp_path):
    from trascrizione.core import audio
    f = tmp_path/"a.mp3"; f.write_bytes(b"x")
    assert audio.validate(str(f))["ok"] is True

def test_validate_bad_ext(tmp_path):
    from trascrizione.core import audio
    f = tmp_path/"a.txt"; f.write_bytes(b"x")
    r = audio.validate(str(f)); assert r["ok"] is False and "formato" in r["error"].lower()

def test_validate_missing():
    from trascrizione.core import audio
    assert audio.validate("nope.mp3")["ok"] is False
```

- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement `audio.py`** — check exists + ext in SUPPORTED; Italian error messages.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: audio file validation`

---

### Task 4: Models registry + curated catalog

**Files:** Create `trascrizione/core/models.py`; Test `tests/test_models.py`

**Interfaces:**
- Consumes: `config.ASR_DIR`, `config.LLM_DIR`.
- Produces:
  - `CATALOG: dict[str, list[dict]]` curato — chiavi `"asr"`,`"llm"`; item `{"repo_id","name","kind","approx_size_bytes","note"}`. ASR es.: `Systran/faster-whisper-small`, `-medium`, `-large-v3`. LLM es.: `bartowski/Qwen2.5-1.5B-Instruct-GGUF`, `Qwen2.5-3B-Instruct-GGUF` (file Q4_K_M).
  - `list_installed(kind: str) -> list[dict]` (scandisce ASR_DIR/LLM_DIR; `{"id","kind","name","size_bytes","path"}`)
  - `model_id(repo_id) -> str` (`/`→`__`)
  - `resolve_path(id, kind) -> Path | None`
  - `delete(id, kind) -> bool`

- [ ] **Step 1: Failing test**
```python
def test_catalog_has_both_kinds():
    from trascrizione.core import models
    assert models.CATALOG["asr"] and models.CATALOG["llm"]

def test_installed_and_delete(data_dir):
    from trascrizione.core import models, config
    d = config.ASR_DIR / "Systran__faster-whisper-small"; d.mkdir(parents=True)
    (d/"model.bin").write_bytes(b"0"*1024)
    items = models.list_installed("asr")
    assert items and items[0]["size_bytes"] >= 1024
    assert models.delete(items[0]["id"], "asr") is True
    assert models.list_installed("asr") == []
```

- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement `models.py`** — hard-coded CATALOG; directory scan summing file sizes; `shutil.rmtree` on delete.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: model registry and curated catalog`

---

### Task 5: Hugging Face Hub integration (search/size/download)

**Files:** Create `trascrizione/core/hf_hub.py`; Test `tests/test_hf_hub.py`

**Interfaces:**
- Consumes: `config.MOCK`, `config.ASR_DIR/LLM_DIR`, `models.model_id`.
- Produces:
  - `search(kind: str, query: str) -> list[dict]` (`{"repo_id","name","downloads","approx_size_bytes"}`; ASR filter `library=ctranslate2`/name contains `faster-whisper`; LLM filter GGUF). In MOCK → lista statica.
  - `estimate_size(repo_id: str, kind: str) -> int` (somma `siblings` size via `HfApi().model_info(files_metadata=True)`; per GGUF preferisce un file Q4_K_M). In MOCK → costante.
  - `download(repo_id: str, kind: str, progress_cb=None) -> str` (snapshot/hf_hub_download in ASR_DIR/LLM_DIR; chiama `progress_cb(frac, msg)`). In MOCK → crea file fittizio e simula progress.

- [ ] **Step 1: Failing test (mock mode)**
```python
def test_search_mock(monkeypatch):
    monkeypatch.setenv("TRASCRIZIONE_MOCK","1")
    import importlib, trascrizione.config as cfg; importlib.reload(cfg)
    from trascrizione.core import hf_hub; importlib.reload(hf_hub)
    res = hf_hub.search("asr","whisper")
    assert isinstance(res, list) and res and "repo_id" in res[0]

def test_download_mock(data_dir, monkeypatch):
    monkeypatch.setenv("TRASCRIZIONE_MOCK","1")
    import importlib, trascrizione.config as cfg; importlib.reload(cfg)
    from trascrizione.core import hf_hub; importlib.reload(hf_hub)
    seen=[]
    path = hf_hub.download("Systran/faster-whisper-small","asr",lambda f,m: seen.append(f))
    assert path and seen and seen[-1] == 1.0
```

- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement `hf_hub.py`** — real path uses `huggingface_hub.HfApi`; mock path returns static data + writes a dummy file and emits progress 0→1.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: hugging face hub search/size/download (mockable)`

---

### Task 6: ASR engine (faster-whisper, mockable)

**Files:** Create `trascrizione/core/asr.py`; Test `tests/test_asr.py`

**Interfaces:**
- Consumes: `config.MOCK`, `hardware.probe`, `models.resolve_path`.
- Produces: `transcribe(path, model_id, language, initial_prompt, progress_cb=None) -> dict` (`{"text","language","duration"}`). Device: `cuda` if `probe()["cuda"]` else `cpu`. In MOCK → returns deterministic text, emits progress.

- [ ] **Step 1: Failing test (mock)** — assert returned `text` non-empty and progress reaches 1.0.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** — real: `from faster_whisper import WhisperModel`; `WhisperModel(path, device=..., compute_type="int8" if cpu else "float16")`; iterate segments, accumulate text, `progress_cb(seg.end/duration)`. mock: ignore model, return fixed Italian text.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: asr engine wrapper (mockable)`

---

### Task 7: LLM rework engine (llama-cpp-python, mockable)

**Files:** Create `trascrizione/core/llm.py`; Test `tests/test_llm.py`

**Interfaces:**
- Produces: `rework(text, system_prompt, model_id, progress_cb=None) -> str`. In MOCK → returns `f"[RIELABORATO]\n{text}"`.

- [ ] **Step 1: Failing test (mock)** — assert output contains the input text.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** — real: `from llama_cpp import Llama`; load GGUF (`n_gpu_layers=-1` if cuda else 0); chat completion with system_prompt + user text; mock returns prefixed text.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: llm rework engine (mockable)`

---

## Phase 2 — FastAPI server

### Task 8: Server skeleton + static + read endpoints

**Files:** Create `trascrizione/app/server.py`, `trascrizione/app/jobs.py`; Test `tests/test_api.py`

**Interfaces:**
- Produces: `create_app() -> FastAPI`. Serves `trascrizione/web` at `/`. Endpoints: `GET /api/hardware`, `GET /api/settings`, `PUT /api/settings`, `GET /api/prompts?kind=`, `POST /api/prompts`, `PUT /api/prompts/{id}`, `DELETE /api/prompts/{id}`, `GET /api/models?kind=`.
- `jobs.py`: `Job` registry with `create()->id`, `push(id, frac, msg, result=None, error=None)`, `stream(id)` async generator (SSE).

- [ ] **Step 1: Failing test** `tests/test_api.py`
```python
from fastapi.testclient import TestClient
def client(monkeypatch):
    monkeypatch.setenv("TRASCRIZIONE_MOCK","1")
    import importlib, trascrizione.config as cfg; importlib.reload(cfg)
    from trascrizione.app import server; importlib.reload(server)
    return TestClient(server.create_app())

def test_hardware_endpoint(monkeypatch):
    c = client(monkeypatch)
    r = c.get("/api/hardware"); assert r.status_code==200 and "ram_total_gb" in r.json()

def test_prompts_endpoint(monkeypatch):
    c = client(monkeypatch)
    r = c.post("/api/prompts", json={"kind":"asr","name":"X","text":"y"})
    assert r.status_code==200
    assert any(p["name"]=="X" for p in c.get("/api/prompts?kind=asr").json())
```

- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement `jobs.py` + `server.py` read/CRUD routes** wiring to core modules; `StaticFiles` mount.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: fastapi server skeleton + read/crud endpoints`

---

### Task 9: Transcribe & rework job endpoints + SSE

**Files:** Modify `trascrizione/app/server.py`; Test add to `tests/test_api.py`

**Interfaces:**
- Produces: `POST /api/transcribe {path,model_id,language,initial_prompt}` → `{"job_id"}`; `POST /api/rework {text,model_id,system_prompt}` → `{"job_id"}`; `GET /api/events/{job_id}` SSE (`data: {frac,msg,result,error}`). Jobs run in `BackgroundTasks`/thread; mock completes quickly.

- [ ] **Step 1: Failing test** — POST transcribe (path to a tmp `.mp3`) returns job_id; poll SSE (or a `GET /api/jobs/{id}` test helper) until result text present.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** — launch worker thread calling `asr.transcribe` / `llm.rework` with `progress_cb` → `jobs.push`; SSE endpoint streams until result/error.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: transcribe/rework jobs with SSE progress`

---

### Task 10: Model assess + download endpoints + SSE

**Files:** Modify `trascrizione/app/server.py`; Test add to `tests/test_api.py`

**Interfaces:**
- Produces: `GET /api/models/search?kind=&q=`; `POST /api/models/assess {repo_id,kind}` → `assess` result (uses `hf_hub.estimate_size`+`hardware.probe`+`hardware.assess`); `POST /api/models/download {repo_id,kind}` → `{"job_id"}`; download progress via SSE; `DELETE /api/models/{id}?kind=`.

- [ ] **Step 1: Failing test (mock)** — assess returns verdict; download job reaches frac 1.0; installed list then non-empty.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: model assess and download endpoints`

---

### Task 11: Save TXT endpoint

**Files:** Modify `trascrizione/app/server.py`; Test add.

**Interfaces:**
- Produces: `POST /api/save-txt {content,suggested_name}` → writes via native save dialog when running under pywebview; in server/mock mode writes to a returned temp path. Returns `{"saved_path"}`.

- [ ] **Step 1: Failing test (mock writes temp).** 
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** — dialog hook injected by `main.py`; fallback temp write.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: save txt endpoint`

---

## Phase 3 — Frontend

### Task 12: Design system + app shell + theme

**Files:** Create `trascrizione/web/index.html`, `css/styles.css`, `js/api.js`

**Interfaces:**
- `css/styles.css`: CSS variables (palette chiaro/scuro, spacing scale, radius, font), reset, layout grid utilities, componenti (button, select, textarea, card, badge, progress, tabs, modal). Nessun overflow: `box-sizing:border-box`, contenitori `min-width:0`, textarea `resize:vertical`.
- `js/api.js`: `api.get/post/put/del(path, body)`, `api.sse(jobId, onMsg)`.
- `index.html`: top bar (titolo, link Impostazioni, toggle tema), `<main>` con due colonne responsive (`grid-template-columns: 1fr 1fr`, collassa a 1 colonna sotto 900px).

- [ ] **Step 1:** Write `styles.css` design system (variabili + componenti, mobile-first, media query).
- [ ] **Step 2:** Write `js/api.js` (fetch wrapper + EventSource).
- [ ] **Step 3:** Write `index.html` shell + theme toggle (persist via `/api/settings`).
- [ ] **Step 4:** Manual check: `scripts/run_dev.ps1` then load `http://127.0.0.1:8765` — shell renders, theme toggles.
- [ ] **Step 5: Commit** — `feat: frontend design system and app shell`

---

### Task 13: Transcribe page

**Files:** Create `trascrizione/web/js/transcribe.js`; Modify `index.html`

**Interfaces:**
- Consumes: `api.js`, endpoints `/api/models?kind=asr|llm`, `/api/prompts`, `/api/transcribe`, `/api/rework`, `/api/events`, `/api/save-txt`.
- UI: drop-zone + file button; row: select modello ASR, select lingua (lista Whisper + "auto"), select prompt ASR + textarea editabile; bottone Trascrivi + progress; pannello sinistro textarea grezza + Salva; pannello destro: select modello LLM, select prompt rework + textarea, bottone Rielabora + progress, textarea rielaborata + Salva.

- [ ] **Step 1:** Build the HTML structure for the transcribe page inside `index.html`.
- [ ] **Step 2:** `transcribe.js` — populate selects from API; file pick (drop + input); start transcribe job, subscribe SSE, fill raw textarea + progress; rework button → job → reworked textarea; save buttons.
- [ ] **Step 3:** Manual check with mock backend: full flow produces deterministic text.
- [ ] **Step 4: Commit** — `feat: transcribe page`

---

### Task 14: Settings page

**Files:** Create `trascrizione/web/settings.html`, `js/settings.js`

**Interfaces:**
- Tabs: **Modelli** (installati ASR/LLM con peso + elimina, default selects) · **Scarica** (catalogo card + ricerca; per item bottone "Analizza" → pannello verdetto badge → "Installa" + progress) · **Prompt** (CRUD asr/rework) · **Hardware** (riepilogo `/api/hardware`) · **Generale** (tema, lingua default).

- [ ] **Step 1:** `settings.html` tab layout (accessible, no overflow, responsive).
- [ ] **Step 2:** `settings.js` — wire all tabs to endpoints; assess→badge (🟢/🟡/🔴) using verdict; download SSE progress; prompt CRUD modal.
- [ ] **Step 3:** Manual check with mock backend.
- [ ] **Step 4: Commit** — `feat: settings page (models/download/prompts/hardware/general)`

---

## Phase 4 — Desktop shell

### Task 15: pywebview entry point

**Files:** Create `trascrizione/app/main.py`; Modify `scripts/run_dev.ps1` note

**Interfaces:**
- `main()`: `config.ensure_dirs()`; pick free port (`socket bind :0`); start uvicorn in daemon thread serving `create_app()`; `webview.create_window("Trascrizione", f"http://127.0.0.1:{port}", width=1200, height=800, min_size=(900,600))`; inject native file-open + save dialogs (`webview.windows[0].create_file_dialog`) consumed by `/api/save-txt` and a `/api/pick-audio` route.
- Add `GET /api/pick-audio` returning a path via native open dialog (only when running under pywebview).

- [ ] **Step 1:** Implement `main.py` (uvicorn thread + webview window + readiness wait on port).
- [ ] **Step 2:** Add `pick-audio`/dialog hook in server, set by `main.py`.
- [ ] **Step 3:** Manual run: `python -m trascrizione.app.main` opens the desktop window; full mock flow works.
- [ ] **Step 4: Commit** — `feat: pywebview desktop shell entry point`

---

## Phase 5 — Test, polish, screenshots

### Task 16: Playwright E2E + screenshots (mock backend)

**Files:** Create `tests/e2e/test_pages.spec.js` (or pytest-playwright `tests/e2e/test_pages.py`), `playwright.config.*`

**Interfaces:**
- Launches mock server (`TRASCRIZIONE_MOCK=1`) on a fixed port; tests both pages.
- Checks per page: no element overflows viewport (`scrollWidth <= clientWidth + 1`), key controls visible, transcribe+rework mock flow fills textareas, settings tabs switch, assess shows a badge. Capture screenshots at 1280×800 and 900×700 into `tests/e2e/screenshots/`.

- [ ] **Step 1:** Write Playwright config + helper to start/stop the mock server.
- [ ] **Step 2:** Write tests for transcribe page (flow + overflow assertion + screenshot).
- [ ] **Step 3:** Write tests for settings page (each tab + assess badge + screenshot).
- [ ] **Step 4:** Run: `npx playwright test` (or `pytest tests/e2e`) → all pass; review screenshots.
- [ ] **Step 5: Commit** — `test: playwright e2e pages with screenshots`

---

### Task 17: Visual polish (frontend-design) + responsive/overflow fixes

**Files:** Modify `css/styles.css`, HTML/JS as needed.

- [ ] **Step 1:** Apply `frontend-design` skill guidance: refine palette, typography scale, spacing, focus states, empty/disabled states.
- [ ] **Step 2:** Re-run Playwright; iterate on any overflow / out-of-order / off-screen issues until screenshots are clean at both sizes.
- [ ] **Step 3:** Verify dark + light themes both clean.
- [ ] **Step 4: Commit** — `style: visual polish and responsive fixes`

---

### Task 18: code-simplifier pass

**Files:** Across backend + frontend (recently changed code).

- [ ] **Step 1:** Run `code-simplifier` agent on backend modules and frontend JS/CSS.
- [ ] **Step 2:** Apply safe simplifications; re-run `pytest` + Playwright to confirm green.
- [ ] **Step 3: Commit** — `refactor: simplify per code-simplifier review`

---

## Phase 6 — Packaging

### Task 19: PyInstaller build

**Files:** Create `packaging/trascrizione.spec`, `scripts/build.ps1`

**Interfaces:**
- one-folder build; bundle `trascrizione/web` as data; collect `faster_whisper`, `ctranslate2`, `llama_cpp`, `pywebview` binaries/data via `collect_all`. Entry: `trascrizione/app/main.py`. Output `dist/Trascrizione/Trascrizione.exe`.

- [ ] **Step 1:** Write `.spec` (Analysis with `datas` for web + `collect_all` hooks; `windowed=True`, name `Trascrizione`).
- [ ] **Step 2:** `scripts/build.ps1`: `pyinstaller packaging/trascrizione.spec --noconfirm`.
- [ ] **Step 3:** Run build; launch `dist/Trascrizione/Trascrizione.exe`; verify window opens and mock-independent UI loads (real backend, no models installed → empty selects + working settings).
- [ ] **Step 4: Commit** — `build: pyinstaller packaging`

---

### Task 20: Inno Setup installer

**Files:** Create `packaging/installer.iss`

**Interfaces:**
- Compiles `dist/Trascrizione/*` into `TrascrizioneSetup.exe`; installs to `{autopf}\Trascrizione`; Start Menu + optional desktop icon; uninstaller. App data dir created on first run by `config.ensure_dirs()`.

- [ ] **Step 1:** Write `installer.iss` (`[Setup]`, `[Files]` from dist folder, `[Icons]`, `[Run]` launch option).
- [ ] **Step 2:** Compile with `ISCC.exe packaging/installer.iss` (if Inno Setup installed; else document the command).
- [ ] **Step 3:** Run the produced setup in a clean folder/VM; verify install → launch → uninstall.
- [ ] **Step 4: Commit** — `build: inno setup installer`

---

## Self-Review (against spec)

**Spec coverage:**
- Multi-format audio + TXT → Task 3, 6, 11. ✔
- Lingua selezionabile → Task 13 (select). ✔
- Due prompt + due textbox + rework manuale → Task 1, 7, 9, 13. ✔
- Gestione prompt salvati → Task 1, 8, 14. ✔
- Select modello ASR (trascrizione + settings) + LLM → Task 13, 14. ✔
- Gestione modelli installati + download HF → Task 4, 5, 10, 14. ✔
- Catalogo curato + ricerca Hub → Task 4, 5, 14. ✔
- Controllo hardware pre-download → Task 2, 10, 14. ✔
- GPU NVIDIA con fallback CPU → Task 2, 6, 7. ✔
- exe + installer → Task 19, 20. ✔
- Test Playwright/CSS/screenshot/responsive → Task 16, 17. ✔
- code-simplifier → Task 18. ✔

**Placeholder scan:** Backend tasks contain runnable code/tests; frontend tasks specify exact files, structures, and endpoints (full markup deferred to implementation but interfaces are explicit). No "TBD".

**Type consistency:** `progress_cb(frac, msg)` signature consistent across hf_hub/asr/llm/jobs; `assess(...)->{"verdict","device",...}` consistent across hardware/server/settings.js; `model_id` normalization (`/`→`__`) consistent across models/hf_hub.

**Risks carried from spec §7:** CUDA bundling (Task 19 defaults CPU, GPU best-effort); installer size (one-folder, no models bundled).
