# Trascrizione — App desktop di trascrizione audio locale

**Data:** 2026-06-26
**Stato:** Design approvato (Approccio A, UI web in shell desktop)

## 1. Obiettivo

App desktop Windows, distribuibile come `.exe` con installer, che trascrive audio
(da più formati) in TXT, in lingue selezionabili, con due livelli di controllo
dell'output tramite prompt salvabili, e che gestisce localmente i modelli AI
scaricati da Hugging Face — con verifica preventiva della compatibilità hardware.

Tutta l'inferenza è **locale e offline**. La rete serve solo per scaricare modelli.

## 2. Requisiti

### Funzionali
1. Caricare un file audio (un file alla volta) in vari formati comuni
   (mp3, wav, m4a, flac, ogg, opus, aac, wma, mp4/audio, ecc.).
2. Trascrivere in TXT con **lingua selezionabile** (auto-detect + lista lingue Whisper).
3. **Due prompt distinti, due textbox distinte:**
   - *Prompt ASR* (vocabolario, nomi propri, punteggiatura, stile) → passato a Whisper
     come `initial_prompt`. Output: trascrizione grezza (textbox 1).
   - *Prompt di rielaborazione* (formato output: verbale, punti elenco, rimozione
     intercalari, ecc.) → applicato **manualmente dopo**, da un LLM che legge la
     textbox 1 e scrive il risultato nella textbox 2.
4. **Gestione prompt salvati:** CRUD di più prompt per entrambe le categorie,
   selezionabili da dropdown e modificabili al volo.
5. **Select del modello ASR** sia nelle impostazioni (default) sia nella pagina di
   trascrizione (prima di trascrivere). Select del modello LLM per la rielaborazione.
6. **Impostazioni → gestione modelli:** elenco modelli installati (nome, tipo, peso,
   elimina) e download di nuovi modelli via API Hugging Face.
7. **Catalogo curato + ricerca Hub** filtrata ai formati compatibili
   (ASR = Whisper/CTranslate2; LLM = GGUF).
8. **Controllo hardware pre-download:** rilevare specifiche macchina (CPU, RAM,
   GPU/VRAM, CUDA), stimare il fabbisogno del modello e indicare con un verdetto
   se gira (🟢 ottimo / 🟡 al limite-lento / 🔴 insufficiente) prima di installarlo.
9. Salvare su file TXT sia la trascrizione grezza sia il testo rielaborato.

### Non funzionali
- Dispositivi misti: alcuni con GPU NVIDIA (usa CUDA se presente, fallback CPU).
- UX moderna, pulita, nessun overflow/testo fuori ordine o fuori schermo.
- Avviabile da `.exe`; installabile su più dispositivi tramite installer.
- Offline dopo il download dei modelli.

## 3. Architettura (Approccio A + UI web in shell desktop)

```
┌─────────────────────────────────────────────────────────────┐
│  Finestra desktop nativa (pywebview)                         │
│  └── carica http://127.0.0.1:<porta-libera>                  │
│        └── Frontend web (HTML/CSS/JS)  ← testabile Playwright │
└───────────────┬─────────────────────────────────────────────┘
                │ REST/JSON + SSE (progress)
┌───────────────▼─────────────────────────────────────────────┐
│  Backend locale FastAPI (uvicorn, thread)                    │
│   core/asr.py     faster-whisper (CTranslate2)               │
│   core/llm.py     llama-cpp-python (GGUF)                    │
│   core/hf_hub.py  huggingface_hub (search/size/download)     │
│   core/hardware.py psutil + nvidia-ml-py (CPU/RAM/GPU/VRAM)  │
│   core/models.py  registry catalogo + installati            │
│   core/storage.py settings + prompt (JSON in user data dir) │
│   core/audio.py   validazione formati (PyAV/ffmpeg bundled)  │
└─────────────────────────────────────────────────────────────┘
```

**Perché un server HTTP locale e non solo il bridge pywebview:** servendo le pagine
via HTTP, le stesse URL sono caricabili in un browser reale → Playwright e
chrome-devtools testano le pagine vere con backend reale o mock. Il bridge JS puro
non esisterebbe in Chromium standalone.

**Porta:** scelta libera a runtime (bind su 127.0.0.1:0), passata a pywebview e ai test.

### Decomposizione moduli (ognuno una responsabilità, interfaccia chiara)

| Modulo | Cosa fa | Interfaccia (sintesi) | Dipende da |
|---|---|---|---|
| `core/asr.py` | Trascrive audio | `transcribe(path, model_id, language, initial_prompt, progress_cb) -> {text, segments}` | faster-whisper, ctranslate2 |
| `core/llm.py` | Rielabora testo | `rework(text, system_prompt, model_id, progress_cb) -> str` | llama-cpp-python |
| `core/models.py` | Registro modelli | `list_installed(kind)`, `resolve_path(id)`, `delete(id)`, `catalog(kind)` | storage, hf_hub |
| `core/hf_hub.py` | Integrazione Hub | `search(query, kind)`, `estimate_size(repo)`, `download(repo, file, progress_cb)` | huggingface_hub |
| `core/hardware.py` | Specifiche + verdetto | `probe() -> HwInfo`, `assess(model_req, hw) -> Verdict` | psutil, nvidia-ml-py |
| `core/storage.py` | Persistenza | `get/set_settings()`, `list/save/delete_prompt(kind, ...)` | filesystem JSON |
| `core/audio.py` | Validazione audio | `validate(path) -> AudioMeta`, `SUPPORTED_EXT` | PyAV |
| `app/server.py` | API + static + SSE | route FastAPI | core/* |
| `app/main.py` | Entry point | avvia uvicorn (thread) + pywebview window | server |

### API backend (bozza endpoint)
- `GET  /api/hardware` → specifiche macchina.
- `GET  /api/models?kind=asr|llm` → installati + catalogo.
- `GET  /api/models/search?kind=&q=` → ricerca Hub filtrata.
- `POST /api/models/assess` `{repo,kind}` → stima risorse + verdetto.
- `POST /api/models/download` `{repo,kind}` → avvia download → `progress_id`.
- `DELETE /api/models/{id}` → elimina installato.
- `GET  /api/prompts?kind=asr|rework` / `POST` / `PUT` / `DELETE` → CRUD prompt.
- `GET/PUT /api/settings` → impostazioni (tema, lingua default, modelli default).
- `POST /api/transcribe` `{path,model_id,language,initial_prompt}` → `job_id`.
- `POST /api/rework` `{text,model_id,system_prompt}` → `job_id`.
- `GET  /api/events/{job_id}` (SSE) → progress/log/result/errore.
- `POST /api/save-txt` `{content,suggested_name}` → salva su disco (dialog nativo pywebview).

### Stima risorse e verdetto hardware
- **Probe:** CPU (nome, core), RAM totale/disponibile (psutil), GPU (nvidia-ml-py:
  nome, VRAM totale/libera), CUDA presente.
- **Fabbisogno modello:**
  - GGUF (LLM): RAM ≈ dimensione_file × 1.1 + overhead contesto (~stimato).
  - Whisper CT2 (ASR): ≈ dimensione_modello × 1.2 + working set (~1 GB).
  - Dimensioni ricavate dai metadati file via `huggingface_hub` (no download).
- **Verdetto:**
  - GPU presente e VRAM_libera ≥ fabbisogno×1.2 → 🟢 "Gira su GPU (veloce)".
  - altrimenti RAM_disponibile ≥ fabbisogno×1.2 → 🟢/🟡 "Gira su CPU" (🟡 se lento/grande).
  - altrimenti → 🔴 "Risorse insufficienti".

## 4. Frontend — pagine e stile

**Stile:** moderno, pulito, tema chiaro/scuro, layout a griglia responsivo, nessun
overflow. Design system minimale (variabili CSS, spaziature coerenti, tipografia
leggibile). Guida estetica con skill `frontend-design`.

### Pagina 1 — Trascrizione
- Area drop + pulsante per selezionare audio (mostra nome/durata/formato).
- Riga controlli: **select modello ASR**, **select lingua**, **select prompt ASR**
  (+ campo editabile), pulsante **Trascrivi** con progress.
- Due pannelli affiancati:
  - Sinistra: **trascrizione grezza** (textbox) + "Salva TXT".
  - Destra: controlli rielaborazione (**select modello LLM**, **select prompt
    rielaborazione** + editabile, pulsante **Rielabora**) + **testo rielaborato**
    (textbox) + "Salva TXT".

### Pagina 2 — Impostazioni
- **Modelli installati:** lista ASR/LLM (nome, tipo, peso, elimina), default selects.
- **Scarica modelli:** catalogo curato (card) + ricerca Hub; per ogni modello
  pannello **Analisi hardware** (fabbisogno vs macchina, badge verdetto) → Installa
  con progress.
- **Prompt:** CRUD prompt ASR e prompt rielaborazione.
- **Hardware:** riepilogo specifiche rilevate.
- **Generale:** tema, lingua default, cartella dati.

## 5. Packaging e distribuzione
- **PyInstaller** (one-folder) impacchetta Python + FastAPI/uvicorn + pywebview +
  faster-whisper/ctranslate2 + llama-cpp-python + asset frontend statici.
- I **modelli NON sono nel bundle**: scaricati a runtime in `%LOCALAPPDATA%\Trascrizione\models`.
- **Inno Setup** (`installer.iss`): installazione in Program Files, shortcut Start
  Menu + desktop, creazione cartella dati, uninstaller.
- **GPU:** ctranslate2 usa CUDA se le librerie sono presenti sul sistema; il bundle
  parte da wheel CPU e rileva la GPU a runtime. *(Rischio: accelerazione CUDA piena
  può richiedere runtime CUDA lato sistema — vedi §7.)*

## 6. Strategia di test (priorità esplicita dell'utente)
- **Modalità dev/mock del backend:** flag che sostituisce ASR/LLM/HF con stub
  deterministici, così i test Playwright girano senza scaricare modelli né GPU.
- **Playwright / chrome-devtools** contro l'URL del server locale: per OGNI pagina
  verificare layout, assenza di overflow, ordine, comportamento responsivo a varie
  dimensioni di finestra, interazioni, e produrre **screenshot** fino a UX ottimale.
- **frontend-design** per la direzione estetica; **code-simplifier** a fine lavoro.
- **Test build/installer:** generare l'exe e verificare l'installer.
- **Test unitari backend:** hardware probe (mockato), stima dimensioni, verdetti,
  storage prompt/settings, validazione audio.
- *Limite onesto:* download e inferenza reali su modelli grandi richiedono rete e
  hardware; il loop automatico di test usa la modalità mock. L'inferenza reale è
  verificata manualmente / documentata come passo a parte.

## 7. Rischi e mitigazioni
- **Bundle CUDA/native libs (ctranslate2, llama-cpp-python):** complesso. Mitigazione:
  default CPU robusto; GPU best-effort con rilevamento runtime; documentare requisiti.
- **Dimensione installer:** native libs pesano. Mitigazione: one-folder, no modelli nel bundle.
- **Compatibilità modelli Hub arbitrari:** filtrare ricerca ai formati supportati;
  validare al download; messaggi chiari se incompatibile.
- **Inferenza LLM su CPU office:** lenta per modelli grandi. Mitigazione: catalogo
  curato con LLM piccoli (es. 1.5B–3B GGUF Q4) e badge verdetto onesti.

## 8. Fuori scope (YAGNI per ora)
- Batch / coda di file (scelto: un file alla volta).
- Output SRT/VTT (scelto: solo TXT).
- Diarizzazione speaker, editing audio, sincronizzazione cloud, account/multiutente.
- macOS/Linux (target: Windows).
