"""Applicazione FastAPI: API REST + SSE + servizio dei file statici del frontend.

Il frontend (cartella ``web``) e' servito sulla root; le API sotto ``/api``.
I dialog nativi (apri/salva file) sono iniettati da ``main.py`` quando l'app gira
dentro pywebview; in assenza si usano fallback adatti ai test.
"""
import asyncio
import os
import sys
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from trascrizione import config
from trascrizione.core import (
    audio, hardware, hf_hub, llm, models, storage, asr,
)
from trascrizione.app import jobs


def _web_dir() -> Path:
    # Frozen (PyInstaller): gli asset sono in sys._MEIPASS; altrimenti accanto al package.
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "trascrizione" / "web"
    return Path(__file__).resolve().parent.parent / "web"


WEB_DIR = _web_dir()

# Provider dei dialog nativi: impostato da main.py (pywebview). None nei test.
_dialogs = {"open_audio": None, "save_txt": None}

# Path audio autorizzati alla riproduzione: solo i file che l'utente ha scelto
# tramite il dialog nativo (unica prova di intento utente mediata dal server).
# Impedisce a /api/audio di servire un path arbitrario del filesystem.
_audio_paths: set[str] = set()


def set_dialogs(open_audio=None, save_txt=None) -> None:
    _dialogs["open_audio"] = open_audio
    _dialogs["save_txt"] = save_txt


def _authorize_audio(path) -> None:
    if path:
        _audio_paths.add(os.path.realpath(str(path)))


# ------------------------------- modelli payload -------------------------------

class SettingsPatch(BaseModel):
    theme: str | None = None
    default_language: str | None = None
    default_asr_model: str | None = None
    default_llm_model: str | None = None


class PromptIn(BaseModel):
    kind: str
    name: str
    text: str


class TranscribeIn(BaseModel):
    path: str
    model_id: str
    language: str = "auto"
    initial_prompt: str = ""


class ReworkIn(BaseModel):
    text: str
    model_id: str
    system_prompt: str = ""


class ModelRef(BaseModel):
    repo_id: str
    kind: str


class SaveTxtIn(BaseModel):
    content: str
    suggested_name: str = "trascrizione.txt"


def _run_in_thread(fn):
    threading.Thread(target=fn, daemon=True).start()


def create_app() -> FastAPI:
    config.ensure_dirs()
    app = FastAPI(title="Trascrizione")

    # ------------------------------ meta / hardware ---------------------------
    @app.get("/api/hardware")
    def get_hardware():
        return hardware.probe()

    @app.get("/api/languages")
    def get_languages():
        return config.LANGUAGES

    # -------------------------------- settings --------------------------------
    @app.get("/api/settings")
    def read_settings():
        return storage.get_settings()

    @app.put("/api/settings")
    def write_settings(patch: SettingsPatch):
        return storage.update_settings(patch.model_dump(exclude_none=True))

    # --------------------------------- prompts --------------------------------
    @app.get("/api/prompts")
    def read_prompts(kind: str):
        return storage.list_prompts(kind)

    @app.post("/api/prompts")
    def create_prompt(p: PromptIn):
        return storage.save_prompt(p.kind, p.name, p.text)

    @app.put("/api/prompts/{prompt_id}")
    def update_prompt(prompt_id: str, p: PromptIn):
        return storage.save_prompt(p.kind, p.name, p.text, id=prompt_id)

    @app.delete("/api/prompts/{prompt_id}")
    def remove_prompt(prompt_id: str):
        storage.delete_prompt(prompt_id)
        return {"ok": True}

    # ---------------------------------- models --------------------------------
    @app.get("/api/models")
    def list_models(kind: str):
        return {"installed": models.list_installed(kind), "catalog": models.catalog(kind)}

    @app.get("/api/models/search")
    def search_models(kind: str, q: str = ""):
        return hf_hub.search(kind, q)

    @app.post("/api/models/assess")
    def assess_model(ref: ModelRef):
        size = hf_hub.estimate_size(ref.repo_id, ref.kind)
        result = hardware.assess(size, ref.kind, hardware.probe())
        result["size_bytes"] = size
        return result

    @app.post("/api/models/download")
    def download_model(ref: ModelRef):
        job_id = jobs.create()

        def work():
            try:
                hf_hub.download(ref.repo_id, ref.kind,
                                lambda f, m: jobs.push(job_id, frac=f, msg=m))
                jobs.finish(job_id, result={"repo_id": ref.repo_id, "kind": ref.kind})
            except Exception as exc:  # noqa: BLE001
                jobs.finish(job_id, error=exc)

        _run_in_thread(work)
        return {"job_id": job_id}

    @app.delete("/api/models/{model_id}")
    def delete_model(model_id: str, kind: str):
        return {"ok": models.delete(model_id, kind)}

    # ------------------------------ audio playback ----------------------------
    @app.get("/api/audio")
    def stream_audio(path: str):
        # Serve SOLO file che l'utente ha scelto nel dialog nativo (vedi
        # _audio_paths). Un client che colpisce 127.0.0.1 non puo' leggere path
        # arbitrari del filesystem anche se ne indovina uno valido.
        # FileResponse onora l'header Range -> seek/scrub nel player funziona.
        if os.path.realpath(path) not in _audio_paths:
            raise HTTPException(status_code=404, detail="File non disponibile.")
        check = audio.validate(path)
        if not check["ok"]:
            raise HTTPException(status_code=404, detail=check["error"])
        return FileResponse(path)

    # ------------------------------- transcribe -------------------------------
    @app.post("/api/transcribe")
    def transcribe(body: TranscribeIn):
        check = audio.validate(body.path)
        if not check["ok"]:
            raise HTTPException(status_code=400, detail=check["error"])
        job_id = jobs.create()

        def work():
            try:
                out = asr.transcribe(body.path, body.model_id, body.language,
                                     body.initial_prompt,
                                     lambda f, m: jobs.push(job_id, frac=f, msg=m))
                jobs.finish(job_id, result=out)
            except Exception as exc:  # noqa: BLE001
                jobs.finish(job_id, error=exc)

        _run_in_thread(work)
        return {"job_id": job_id}

    @app.post("/api/rework")
    def rework(body: ReworkIn):
        if not body.text.strip():
            raise HTTPException(status_code=400, detail="Nessun testo da rielaborare.")
        job_id = jobs.create()

        def work():
            try:
                out = llm.rework(body.text, body.system_prompt, body.model_id,
                                 lambda f, m: jobs.push(job_id, frac=f, msg=m))
                jobs.finish(job_id, result={"text": out})
            except Exception as exc:  # noqa: BLE001
                jobs.finish(job_id, error=exc)

        _run_in_thread(work)
        return {"job_id": job_id}

    @app.get("/api/events/{job_id}")
    async def events(job_id: str):
        async def gen():
            while True:
                yield jobs.sse_event(job_id)
                snap = jobs.snapshot(job_id)
                if snap is None or snap["done"]:
                    break
                await asyncio.sleep(0.15)
        return StreamingResponse(gen(), media_type="text/event-stream")

    # -------------------------------- file I/O --------------------------------
    @app.get("/api/pick-audio")
    def pick_audio():
        if _dialogs["open_audio"]:
            path = _dialogs["open_audio"]()
            _authorize_audio(path)  # abilita la riproduzione del file scelto
            return {"path": path}
        if config.MOCK:
            # in mock generiamo un campione reale, cosi' il flusso e' testabile
            sample = config.DATA_DIR / "campione.mp3"
            if not sample.exists():
                sample.write_bytes(b"RIFF\x00\x00\x00\x00mock audio sample")
            _authorize_audio(str(sample))
            return {"path": str(sample)}
        raise HTTPException(status_code=501, detail="Dialog non disponibile.")

    @app.post("/api/save-txt")
    def save_txt(body: SaveTxtIn):
        if _dialogs["save_txt"]:
            saved = _dialogs["save_txt"](body.content, body.suggested_name)
            return {"saved_path": saved}
        # fallback (test / headless): scrive nella data dir
        target = config.DATA_DIR / body.suggested_name
        target.write_text(body.content, encoding="utf-8")
        return {"saved_path": str(target)}

    # ----------------------- frontend statico (catch-all) ---------------------
    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return app
