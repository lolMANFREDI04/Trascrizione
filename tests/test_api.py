import importlib
import json

from fastapi.testclient import TestClient


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("TRASCRIZIONE_MOCK", "1")
    import trascrizione.config as cfg
    importlib.reload(cfg)
    # ricarica i moduli che leggono config a import-time
    from trascrizione.core import models, hf_hub, asr, llm, audio, hardware, storage
    for m in (hardware, storage, audio, models, hf_hub, asr, llm):
        importlib.reload(m)
    from trascrizione.app import jobs, server
    importlib.reload(jobs)
    importlib.reload(server)
    return TestClient(server.create_app())


def _drain(client, job_id):
    """Consuma lo stream SSE e ritorna l'ultimo snapshot."""
    last = None
    with client.stream("GET", f"/api/events/{job_id}") as r:
        for line in r.iter_lines():
            if line.startswith("data: "):
                last = json.loads(line[6:])
    return last


def test_hardware_endpoint(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    r = c.get("/api/hardware")
    assert r.status_code == 200 and "ram_total_gb" in r.json()


def test_settings_endpoint(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    assert c.get("/api/settings").json()["theme"] == "dark"
    c.put("/api/settings", json={"theme": "light"})
    assert c.get("/api/settings").json()["theme"] == "light"


def test_prompts_endpoint(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    r = c.post("/api/prompts", json={"kind": "asr", "name": "X", "text": "y"})
    assert r.status_code == 200
    pid = r.json()["id"]
    names = [p["name"] for p in c.get("/api/prompts?kind=asr").json()]
    assert "X" in names
    c.delete(f"/api/prompts/{pid}")
    assert c.get("/api/prompts?kind=asr").json() == []


def test_models_endpoint(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    data = c.get("/api/models?kind=asr").json()
    assert "installed" in data and "catalog" in data and data["catalog"]


def test_assess_endpoint(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    r = c.post("/api/models/assess",
               json={"repo_id": "Systran/faster-whisper-small", "kind": "asr"})
    body = r.json()
    assert body["verdict"] in ("ok", "tight", "insufficient") and "size_bytes" in body


def test_download_then_installed(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    job = c.post("/api/models/download",
                 json={"repo_id": "Systran/faster-whisper-small", "kind": "asr"}).json()
    snap = _drain(c, job["job_id"])
    assert snap and snap["done"] and snap["frac"] == 1.0
    installed = c.get("/api/models?kind=asr").json()["installed"]
    assert any(m["name"] == "Systran/faster-whisper-small" for m in installed)


def test_transcribe_flow(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    audio_file = tmp_path / "a.mp3"
    audio_file.write_bytes(b"x")
    job = c.post("/api/transcribe", json={
        "path": str(audio_file), "model_id": "any",
        "language": "it", "initial_prompt": "vocabolario"}).json()
    snap = _drain(c, job["job_id"])
    assert snap["done"] and snap["result"]["text"].strip()


def test_transcribe_rejects_bad_file(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    bad = tmp_path / "a.txt"
    bad.write_bytes(b"x")
    r = c.post("/api/transcribe", json={"path": str(bad), "model_id": "any"})
    assert r.status_code == 400


def test_rework_flow(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    job = c.post("/api/rework", json={
        "text": "testo grezzo", "model_id": "any",
        "system_prompt": "Formatta"}).json()
    snap = _drain(c, job["job_id"])
    assert snap["done"] and "testo grezzo" in snap["result"]["text"]


def test_audio_endpoint_serves_picked_file(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    # il pick (mock) autorizza un file campione; solo allora /api/audio lo serve
    picked = c.get("/api/pick-audio").json()["path"]
    r = c.get("/api/audio", params={"path": picked})
    assert r.status_code == 200 and r.content


def test_audio_endpoint_rejects_unauthorized_path(tmp_path, monkeypatch):
    """Path traversal / arbitrary read: un file valido mai scelto dall'utente
    non deve essere servito, anche se esiste ed e' un'estensione audio."""
    c = make_client(tmp_path, monkeypatch)
    secret = tmp_path / "altro.mp3"
    secret.write_bytes(b"contenuto non autorizzato")
    r = c.get("/api/audio", params={"path": str(secret)})
    assert r.status_code == 404


def test_save_txt_fallback(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    r = c.post("/api/save-txt", json={"content": "ciao", "suggested_name": "out.txt"})
    assert r.status_code == 200
    from pathlib import Path
    assert Path(r.json()["saved_path"]).read_text(encoding="utf-8") == "ciao"
