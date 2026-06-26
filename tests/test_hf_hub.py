import importlib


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
