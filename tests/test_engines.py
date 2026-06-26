import importlib


def _reload_mock(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("TRASCRIZIONE_MOCK", "1")
    import trascrizione.config as cfg
    importlib.reload(cfg)
    from trascrizione.core import hardware, models, asr, llm
    for m in (hardware, models, asr, llm):
        importlib.reload(m)
    return asr, llm


def test_asr_mock(monkeypatch, tmp_path):
    asr, _ = _reload_mock(monkeypatch, tmp_path)
    seen = []
    out = asr.transcribe("x.mp3", "any", "it", "vocabolario",
                         lambda f, m: seen.append(f))
    assert out["text"].strip() and seen[-1] == 1.0


def test_llm_mock_contains_input(monkeypatch, tmp_path):
    _, llm = _reload_mock(monkeypatch, tmp_path)
    out = llm.rework("testo grezzo", "Formatta come verbale", "any")
    assert "testo grezzo" in out
