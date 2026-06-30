"""Motore ASR basato su faster-whisper (CTranslate2).

Sceglie automaticamente CUDA se disponibile, altrimenti CPU. In modalita' MOCK
restituisce un testo deterministico senza caricare alcun modello.
"""
import threading
import time

from trascrizione import config
from trascrizione.core import hardware, models

_MOCK_TEXT = (
    "Questa e' una trascrizione di prova generata in modalita' mock. "
    "Il testo serve a verificare l'interfaccia senza eseguire un modello reale."
)

# Poller di feedback: faster-whisper non espone progresso intra-finestra e su
# clip brevi emette i segmenti in blocco alla fine, percio' la barra resterebbe
# a 0 per tutta l'inferenza. Il poller avanza a tempo, raffinato dal progresso
# reale dei segmenti via max().
_POLL = 0.5
# ponytail: fattore tempo-reale stimato (CPU). E' solo per la fluidita': il
# poller cappa a 0.98 e usa max() col dato reale, quindi una stima imprecisa
# resta sicura. Calibrabile se serve maggiore precisione.
_RTF = 1.0


def _device():
    return "cuda" if hardware.probe().get("cuda") else "cpu"


def _spawn_progress(progress_cb, total, seg_state, stop):
    """Thread che riporta una stima fluida del progresso fino a stop.set()."""
    t0 = time.time()

    def poll():
        while not stop.is_set():
            est = min((time.time() - t0) / (total * _RTF), 1.0) if total else 0.0
            frac = 0.1 + 0.88 * max(seg_state["frac"], est)
            progress_cb(min(frac, 0.98), "Trascrizione in corso...")
            stop.wait(_POLL)

    th = threading.Thread(target=poll, daemon=True)
    th.start()
    return th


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

    if progress_cb:
        progress_cb(0.05, "Caricamento modello...")
    from faster_whisper import WhisperModel
    device = _device()
    compute_type = "float16" if device == "cuda" else "int8"
    model = WhisperModel(str(model_path), device=device, compute_type=compute_type)

    lang = None if (not language or language == "auto") else language
    segments, info = model.transcribe(
        path, language=lang, initial_prompt=initial_prompt or None,
    )
    total = info.duration or 0.0

    # progresso fluido durante l'inferenza (vedi _spawn_progress); i segmenti
    # aggiornano il dato reale, il poller lo mostra.
    seg_state = {"frac": 0.0}
    stop = threading.Event()
    poller = _spawn_progress(progress_cb, total, seg_state, stop) if (progress_cb and total) else None

    parts = []
    try:
        for seg in segments:
            parts.append(seg.text)
            if total:
                seg_state["frac"] = min(seg.end / total, 1.0)
    finally:
        stop.set()
        if poller:
            poller.join(timeout=1.0)
    if progress_cb:
        progress_cb(1.0, "Trascrizione completata")
    return {
        "text": "".join(parts).strip(),
        "language": info.language,
        "duration": total,
    }
