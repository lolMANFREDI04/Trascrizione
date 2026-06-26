"""Fixture E2E: avvia il server FastAPI in mock mode e lo popola di dati di test."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _get(base, path):
    with urllib.request.urlopen(base + path, timeout=5) as r:
        return json.loads(r.read().decode())


def _post(base, path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


def _wait_http(base, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            _get(base, "/api/hardware")
            return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("server non pronto")


def _wait_installed(base, kind, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _get(base, f"/api/models?kind={kind}")["installed"]:
            return
        time.sleep(0.1)
    raise RuntimeError(f"modello {kind} non installato")


def _seed(base):
    _post(base, "/api/models/download",
          {"repo_id": "Systran/faster-whisper-small", "kind": "asr"})
    _post(base, "/api/models/download",
          {"repo_id": "bartowski/Qwen2.5-1.5B-Instruct-GGUF", "kind": "llm"})
    _wait_installed(base, "asr")
    _wait_installed(base, "llm")
    _post(base, "/api/prompts",
          {"kind": "asr", "name": "Medico", "text": "Termini: anamnesi, paziente."})
    _post(base, "/api/prompts",
          {"kind": "rework", "name": "Verbale", "text": "Riscrivi come verbale in punti elenco."})


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    data = tmp_path_factory.mktemp("appdata")
    port = _free_port()
    env = dict(os.environ, TRASCRIZIONE_MOCK="1", LOCALAPPDATA=str(data))
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "trascrizione.app.server:create_app",
         "--factory", "--host", "127.0.0.1", "--port", str(port)],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        _wait_http(base)
        _seed(base)
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
