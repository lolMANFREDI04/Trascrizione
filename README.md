# Trascrizione

App desktop Windows per **trascrivere audio in testo** in locale (offline), con
rielaborazione opzionale tramite LLM e gestione dei modelli AI scaricati da
Hugging Face. Interfaccia web moderna dentro una finestra desktop nativa
(`pywebview`), distribuibile come `.exe` con installer.

## Funzionalità

- Trascrizione audio (mp3, wav, m4a, flac, ogg, opus, mp4…) → TXT, un file alla volta.
- Lingua selezionabile (rilevamento automatico + lista).
- **Due prompt distinti**: uno per la trascrizione (vocabolario/punteggiatura,
  passato a Whisper) e uno per la **rielaborazione** del testo via LLM, avviabile
  separatamente in una seconda casella di testo.
- Prompt salvabili e riutilizzabili (CRUD).
- Scelta del modello di trascrizione (ASR) e di rielaborazione (LLM).
- Gestione modelli: elenco installati, eliminazione, **download da Hugging Face**
  (catalogo curato + ricerca Hub).
- **Analisi hardware preventiva**: prima dell'installazione stima RAM/VRAM richieste
  e indica se il modello gira (🟢 compatibile / 🟡 al limite / 🔴 insufficiente).
- Rilevamento automatico GPU NVIDIA (CUDA) con fallback su CPU.

## Architettura

- **Backend**: FastAPI (uvicorn) in thread, su `127.0.0.1` porta libera.
- **ASR**: `faster-whisper` (CTranslate2). **LLM**: `llama-cpp-python` (GGUF).
- **Shell desktop**: `pywebview` (WebView2) che carica il frontend servito in locale.
- **Frontend**: HTML/CSS/JS vanilla in `trascrizione/web`.
- I modelli si scaricano a runtime in `%LOCALAPPDATA%\Trascrizione\models`.

## Sviluppo

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# avvio da sorgente
.\.venv\Scripts\python.exe -m trascrizione.app.main
```

### Test

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pytest          # unit + API + E2E
```

I test girano in **mock mode** (`TRASCRIZIONE_MOCK=1`): ASR/LLM/HF sono sostituiti
da stub deterministici, quindi non serve scaricare modelli né avere una GPU.

## Build dell'eseguibile e installer

```powershell
.\scripts\build.ps1                 # -> dist\Trascrizione\Trascrizione.exe
ISCC packaging\installer.iss        # -> dist_installer\TrascrizioneSetup.exe (richiede Inno Setup)
```

> Nota GPU: il bundle parte dalle wheel CPU e usa la GPU NVIDIA se le librerie
> CUDA sono presenti sul sistema. `llama-cpp-python` su Windows va installato dalle
> wheel precompilate: `--extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu`.
