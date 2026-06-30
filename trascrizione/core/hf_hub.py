"""Integrazione Hugging Face Hub: ricerca, stima dimensione, download.

In modalita' MOCK tutte le funzioni restituiscono dati statici e simulano il
progresso, cosi' i test e la UI dev girano senza rete.
"""
import threading

from trascrizione import config
from trascrizione.core import models

# Intervallo (s) di polling della dimensione su disco per il progresso download.
_POLL_INTERVAL = 0.5

# --- dati statici per la modalita' mock ---------------------------------------
_MOCK_SEARCH = {
    "asr": [
        {"repo_id": "Systran/faster-whisper-small", "name": "faster-whisper-small",
         "downloads": 120000, "approx_size_bytes": 484_000_000},
        {"repo_id": "Systran/faster-whisper-large-v3", "name": "faster-whisper-large-v3",
         "downloads": 95000, "approx_size_bytes": 3_090_000_000},
    ],
    "llm": [
        {"repo_id": "bartowski/Qwen2.5-3B-Instruct-GGUF", "name": "Qwen2.5-3B-Instruct-GGUF",
         "downloads": 50000, "approx_size_bytes": 2_100_000_000},
    ],
}
_MOCK_SIZE = 484_000_000


def search(kind: str, query: str) -> list:
    if config.MOCK:
        q = (query or "").lower()
        return [m for m in _MOCK_SEARCH.get(kind, []) if q in m["repo_id"].lower()] \
            or _MOCK_SEARCH.get(kind, [])

    from huggingface_hub import HfApi
    api = HfApi()
    if kind == "asr":
        results = api.list_models(search=query or "faster-whisper",
                                  library="ctranslate2", limit=25, sort="downloads")
    else:
        results = api.list_models(search=(query or "") + " GGUF",
                                  limit=25, sort="downloads")
    out = []
    for m in results:
        rid = m.id
        if kind == "llm" and "gguf" not in rid.lower():
            continue
        out.append({
            "repo_id": rid,
            "name": rid.split("/")[-1],
            "downloads": getattr(m, "downloads", 0) or 0,
            "approx_size_bytes": 0,  # calcolata su richiesta da estimate_size
        })
    return out


def _pick_gguf(siblings):
    """Sceglie il file GGUF quantizzato preferito (Q4_K_M se presente, altrimenti il primo)."""
    ggufs = [s for s in siblings if s.rfilename.lower().endswith(".gguf")]
    if not ggufs:
        return None
    return next((s for s in ggufs if "q4_k_m" in s.rfilename.lower()), ggufs[0])


def estimate_size(repo_id: str, kind: str) -> int:
    if config.MOCK:
        return _MOCK_SIZE

    from huggingface_hub import HfApi
    api = HfApi()
    info = api.model_info(repo_id, files_metadata=True)
    siblings = info.siblings or []
    if kind == "llm":
        pick = _pick_gguf(siblings)
        if pick is not None:
            return int(pick.size or 0)
    # ASR / altro: somma dei pesi (esclude file accessori minori).
    return int(sum((s.size or 0) for s in siblings))


def _gguf_filename(repo_id: str) -> str:
    from huggingface_hub import HfApi
    info = HfApi().model_info(repo_id, files_metadata=True)
    pick = _pick_gguf(info.siblings or [])
    if pick is None:
        raise FileNotFoundError(f"Nessun file GGUF in {repo_id}")
    return pick.rfilename


def download(repo_id: str, kind: str, progress_cb=None) -> str:
    """Scarica il modello nella cartella dedicata. Ritorna il path locale."""
    target = (config.ASR_DIR if kind == "asr" else config.LLM_DIR) / models.model_id(repo_id)

    if config.MOCK:
        target.mkdir(parents=True, exist_ok=True)
        (target / "model.bin").write_bytes(b"0" * 1024)
        for frac in (0.0, 0.33, 0.66, 1.0):
            if progress_cb:
                progress_cb(frac, f"Download mock {int(frac * 100)}%")
        return str(target)

    target.mkdir(parents=True, exist_ok=True)
    if progress_cb:
        progress_cb(0.0, "Avvio download...")

    # HF non espone callback di progresso: stimiamo la dimensione totale e
    # leggiamo i byte gia' scritti su disco da un thread di polling, cosi' la
    # barra avanza durante il download invece di restare ferma a 0%.
    stop = threading.Event()
    poller = None
    if progress_cb:
        try:
            total = estimate_size(repo_id, kind)
        except Exception:  # noqa: BLE001 - stima best-effort, il download resta valido
            total = 0
        if total > 0:
            poller = threading.Thread(
                target=_poll_progress, args=(target, total, progress_cb, stop), daemon=True)
            poller.start()

    try:
        if kind == "llm":
            from huggingface_hub import hf_hub_download
            fname = _gguf_filename(repo_id)
            hf_hub_download(repo_id=repo_id, filename=fname,
                            local_dir=str(target), local_dir_use_symlinks=False)
        else:
            from huggingface_hub import snapshot_download
            snapshot_download(repo_id=repo_id, local_dir=str(target),
                              local_dir_use_symlinks=False)
    finally:
        stop.set()
        if poller:
            poller.join(timeout=1.0)
    if progress_cb:
        progress_cb(1.0, "Download completato")
    return str(target)


def _poll_progress(target, total, progress_cb, stop) -> None:
    """Riporta byte-su-disco / totale finche' ``stop`` non e' settato (cap a 0.99)."""
    while not stop.is_set():
        try:
            done = sum(f.stat().st_size for f in target.rglob("*") if f.is_file())
        except OSError:
            done = 0
        progress_cb(min(done / total, 0.99), "Download in corso...")
        stop.wait(_POLL_INTERVAL)
