"""Persistenza di impostazioni e prompt salvati (file JSON nella data dir).

Due categorie di prompt:
- ``asr``    -> suggerimento passato a Whisper (vocabolario, punteggiatura, stile)
- ``rework`` -> istruzioni di formato per la rielaborazione LLM
"""
import json
import re

from trascrizione import config

DEFAULT_SETTINGS = {
    "theme": "dark",
    "default_language": "auto",
    "default_asr_model": None,
    "default_llm_model": None,
}

VALID_KINDS = ("asr", "rework")


def _read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return fallback


def _write_json(path, data):
    config.ensure_dirs()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ----------------------------- settings ---------------------------------------

def get_settings() -> dict:
    stored = _read_json(config.SETTINGS_PATH, {})
    return {**DEFAULT_SETTINGS, **stored}


def update_settings(patch: dict) -> dict:
    merged = {**get_settings(), **patch}
    _write_json(config.SETTINGS_PATH, merged)
    return merged


# ------------------------------ prompts ---------------------------------------

def _all_prompts() -> list:
    return _read_json(config.PROMPTS_PATH, [])


def list_prompts(kind: str) -> list:
    return [p for p in _all_prompts() if p.get("kind") == kind]


def _slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "prompt"
    existing = {p["id"] for p in _all_prompts()}
    if base not in existing:
        return base
    n = 2
    while f"{base}-{n}" in existing:
        n += 1
    return f"{base}-{n}"


def save_prompt(kind: str, name: str, text: str, id: str | None = None) -> dict:
    if kind not in VALID_KINDS:
        raise ValueError(f"kind non valido: {kind}")
    prompts = _all_prompts()
    if id:
        for p in prompts:
            if p["id"] == id:
                p.update(kind=kind, name=name, text=text)
                _write_json(config.PROMPTS_PATH, prompts)
                return p
    item = {"id": _slug(name), "kind": kind, "name": name, "text": text}
    prompts.append(item)
    _write_json(config.PROMPTS_PATH, prompts)
    return item


def delete_prompt(id: str) -> None:
    prompts = [p for p in _all_prompts() if p["id"] != id]
    _write_json(config.PROMPTS_PATH, prompts)
