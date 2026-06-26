"""Percorsi, costanti e flag globali dell'applicazione.

Tutto lo stato persistente vive in `%LOCALAPPDATA%\\Trascrizione`. I modelli non
sono mai inclusi nel bundle: vengono scaricati a runtime in `models/asr` e
`models/llm`.
"""
import os
from pathlib import Path

# Modalita' mock: ASR/LLM/HF sostituiti da stub deterministici (test, CI, UI dev).
MOCK = os.getenv("TRASCRIZIONE_MOCK", "0") == "1"

DATA_DIR = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "Trascrizione"
MODELS_DIR = DATA_DIR / "models"
ASR_DIR = MODELS_DIR / "asr"
LLM_DIR = MODELS_DIR / "llm"
SETTINGS_PATH = DATA_DIR / "settings.json"
PROMPTS_PATH = DATA_DIR / "prompts.json"

# Estensioni audio accettate (decodifica via PyAV/ffmpeg incluso in faster-whisper).
SUPPORTED_AUDIO_EXT = {
    ".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus",
    ".aac", ".wma", ".mp4", ".webm", ".mkv", ".mpeg", ".mpga",
}

# Lingue principali supportate da Whisper (codice ISO -> etichetta IT).
LANGUAGES = {
    "auto": "Rilevamento automatico",
    "it": "Italiano",
    "en": "Inglese",
    "fr": "Francese",
    "de": "Tedesco",
    "es": "Spagnolo",
    "pt": "Portoghese",
    "nl": "Olandese",
    "ru": "Russo",
    "zh": "Cinese",
    "ja": "Giapponese",
    "ar": "Arabo",
}


def ensure_dirs() -> None:
    """Crea le cartelle dati se mancanti (idempotente)."""
    for d in (DATA_DIR, MODELS_DIR, ASR_DIR, LLM_DIR):
        d.mkdir(parents=True, exist_ok=True)
