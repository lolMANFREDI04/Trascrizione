"""Registro dei modelli: catalogo curato + modelli installati su disco.

Un modello installato e' una sottocartella di ``ASR_DIR``/``LLM_DIR`` il cui nome
e' l'id normalizzato del repo HF (``/`` -> ``__``).
"""
import shutil

from trascrizione import config

# Catalogo curato di modelli compatibili e testati.
CATALOG = {
    "asr": [
        {"repo_id": "Systran/faster-whisper-small", "name": "Whisper Small (veloce)",
         "kind": "asr", "approx_size_bytes": 484_000_000,
         "note": "Leggero, buono su CPU. Ideale per macchine modeste."},
        {"repo_id": "Systran/faster-whisper-medium", "name": "Whisper Medium (equilibrato)",
         "kind": "asr", "approx_size_bytes": 1_530_000_000,
         "note": "Buon compromesso qualita'/velocita'. Consigliata GPU o RAM >= 8 GB."},
        {"repo_id": "Systran/faster-whisper-large-v3", "name": "Whisper Large v3 (massima qualita')",
         "kind": "asr", "approx_size_bytes": 3_090_000_000,
         "note": "Massima accuratezza. Consigliata GPU dedicata."},
    ],
    "llm": [
        {"repo_id": "bartowski/Qwen2.5-1.5B-Instruct-GGUF", "name": "Qwen2.5 1.5B (leggero)",
         "kind": "llm", "approx_size_bytes": 1_120_000_000,
         "note": "Rielaborazione rapida anche su CPU. File Q4_K_M."},
        {"repo_id": "bartowski/Qwen2.5-3B-Instruct-GGUF", "name": "Qwen2.5 3B (qualita')",
         "kind": "llm", "approx_size_bytes": 2_100_000_000,
         "note": "Rielaborazione piu' curata. Consigliata RAM >= 8 GB o GPU."},
    ],
}


def model_id(repo_id: str) -> str:
    return repo_id.replace("/", "__")


def repo_from_id(model_id_str: str) -> str:
    return model_id_str.replace("__", "/")


def _dir_for(kind: str):
    return config.ASR_DIR if kind == "asr" else config.LLM_DIR


def _dir_size(path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def list_installed(kind: str) -> list:
    base = _dir_for(kind)
    if not base.exists():
        return []
    items = []
    for d in sorted(base.iterdir()):
        if d.is_dir():
            items.append({
                "id": d.name,
                "kind": kind,
                "name": repo_from_id(d.name),
                "size_bytes": _dir_size(d),
                "path": str(d),
            })
    return items


def is_installed(model_id_str: str, kind: str) -> bool:
    return (_dir_for(kind) / model_id_str).is_dir()


def resolve_path(model_id_str: str, kind: str):
    p = _dir_for(kind) / model_id_str
    return p if p.is_dir() else None


def delete(model_id_str: str, kind: str) -> bool:
    p = _dir_for(kind) / model_id_str
    if p.is_dir():
        shutil.rmtree(p)
        return True
    return False


def catalog(kind: str) -> list:
    """Catalogo arricchito con lo stato di installazione."""
    out = []
    for m in CATALOG.get(kind, []):
        item = dict(m)
        item["id"] = model_id(m["repo_id"])
        item["installed"] = is_installed(item["id"], kind)
        out.append(item)
    return out
