"""Registro dei job asincroni con progress per lo streaming SSE.

I worker (ASR/LLM/download) girano in thread separati e aggiornano lo stato del
job tramite ``push``. L'endpoint SSE legge lo stato con ``snapshot`` finche' il
job non e' concluso (``done``).
"""
import json
import threading
import uuid

_jobs: dict[str, dict] = {}
_lock = threading.Lock()


def create() -> str:
    job_id = uuid.uuid4().hex
    with _lock:
        _jobs[job_id] = {"frac": 0.0, "msg": "In coda...",
                         "result": None, "error": None, "done": False}
    return job_id


def push(job_id, frac=None, msg=None, result=None, error=None, done=False) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            return
        if frac is not None:
            job["frac"] = round(float(frac), 4)
        if msg is not None:
            job["msg"] = msg
        if result is not None:
            job["result"] = result
        if error is not None:
            job["error"] = error
            job["done"] = True
        if done:
            job["done"] = True


def snapshot(job_id) -> dict | None:
    with _lock:
        job = _jobs.get(job_id)
        return dict(job) if job else None


def finish(job_id, result=None, error=None) -> None:
    if error is not None:
        push(job_id, error=str(error))
    else:
        push(job_id, frac=1.0, result=result, done=True)


def sse_event(job_id) -> str:
    snap = snapshot(job_id) or {"error": "job inesistente", "done": True}
    return f"data: {json.dumps(snap, ensure_ascii=False)}\n\n"
