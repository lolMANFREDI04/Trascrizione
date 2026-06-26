"""Validazione del file audio in ingresso (esistenza + estensione supportata)."""
import os

from trascrizione import config

SUPPORTED = config.SUPPORTED_AUDIO_EXT


def validate(path: str) -> dict:
    if not path or not os.path.isfile(path):
        return {"ok": False, "ext": None, "error": "File non trovato."}
    ext = os.path.splitext(path)[1].lower()
    if ext not in config.SUPPORTED_AUDIO_EXT:
        supported = ", ".join(sorted(e.lstrip(".") for e in config.SUPPORTED_AUDIO_EXT))
        return {"ok": False, "ext": ext,
                "error": f"Formato non supportato ({ext}). Ammessi: {supported}."}
    return {"ok": True, "ext": ext, "error": None}
