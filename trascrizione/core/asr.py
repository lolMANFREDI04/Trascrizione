"""Motore ASR basato su faster-whisper (CTranslate2).

Sceglie automaticamente CUDA se disponibile, altrimenti CPU. In modalita' MOCK
restituisce un testo deterministico senza caricare alcun modello.
"""
from trascrizione import config
from trascrizione.core import hardware, models

_MOCK_TEXT = (
    "Questa e' una trascrizione di prova generata in modalita' mock. "
    "Il testo serve a verificare l'interfaccia senza eseguire un modello reale."
)


def _device():
    return "cuda" if hardware.probe().get("cuda") else "cpu"


def transcribe(path: str, model_id: str, language: str,
               initial_prompt: str = "", progress_cb=None) -> dict:
    if config.MOCK:
        for frac in (0.0, 0.5, 1.0):
            if progress_cb:
                progress_cb(frac, f"Trascrizione mock {int(frac * 100)}%")
        return {"text": _MOCK_TEXT, "language": language or "it", "duration": 1.0}

    model_path = models.resolve_path(model_id, "asr")
    if model_path is None:
        raise FileNotFoundError(f"Modello ASR non installato: {model_id}")

    from faster_whisper import WhisperModel
    device = _device()
    compute_type = "float16" if device == "cuda" else "int8"
    model = WhisperModel(str(model_path), device=device, compute_type=compute_type)

    lang = None if (not language or language == "auto") else language
    segments, info = model.transcribe(
        path, language=lang, initial_prompt=initial_prompt or None,
    )
    total = info.duration or 0.0
    parts = []
    for seg in segments:
        parts.append(seg.text)
        if progress_cb and total:
            progress_cb(min(seg.end / total, 0.99), "Trascrizione in corso...")
    if progress_cb:
        progress_cb(1.0, "Trascrizione completata")
    return {
        "text": "".join(parts).strip(),
        "language": info.language,
        "duration": total,
    }
