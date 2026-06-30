import importlib
import time
from pathlib import Path


def _reload_mock(monkeypatch):
    monkeypatch.setenv("TRASCRIZIONE_MOCK", "1")
    import trascrizione.config as cfg
    importlib.reload(cfg)
    from trascrizione.core import models, hf_hub
    importlib.reload(models)
    importlib.reload(hf_hub)
    return cfg, hf_hub


def test_search_mock(monkeypatch):
    _, hf_hub = _reload_mock(monkeypatch)
    res = hf_hub.search("asr", "whisper")
    assert isinstance(res, list) and res and "repo_id" in res[0]


def test_estimate_size_mock(monkeypatch):
    _, hf_hub = _reload_mock(monkeypatch)
    assert hf_hub.estimate_size("Systran/faster-whisper-small", "asr") > 0


def test_download_mock(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    _, hf_hub = _reload_mock(monkeypatch)
    seen = []
    path = hf_hub.download("Systran/faster-whisper-small", "asr",
                           lambda f, m: seen.append(f))
    assert path and seen and seen[-1] == 1.0


def test_download_reports_intermediate_progress(tmp_path, monkeypatch):
    """Real (non-mock) download must report progress between 0 and 1 while the
    HF call runs, not just 0% then 100% (otherwise the UI bar looks frozen)."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("TRASCRIZIONE_MOCK", raising=False)
    import trascrizione.config as cfg
    importlib.reload(cfg)
    from trascrizione.core import models, hf_hub
    importlib.reload(models)
    importlib.reload(hf_hub)

    monkeypatch.setattr(hf_hub, "_POLL_INTERVAL", 0.02)
    monkeypatch.setattr(hf_hub, "estimate_size", lambda repo_id, kind: 1000)

    import huggingface_hub

    def fake_snapshot(repo_id, local_dir, local_dir_use_symlinks=False):
        f = Path(local_dir) / "model.bin"
        for n in (200, 500, 1000):
            f.write_bytes(b"0" * n)
            time.sleep(0.05)

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snapshot)

    seen = []
    hf_hub.download("Systran/faster-whisper-small", "asr",
                    lambda f, _m: seen.append(f))
    assert seen[-1] == 1.0
    assert any(0.0 < f < 1.0 for f in seen), f"no intermediate progress: {seen}"
