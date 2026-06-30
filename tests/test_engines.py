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


def test_asr_reports_progress_during_load_and_inference(monkeypatch, tmp_path):
    """La barra deve muoversi presto (caricamento modello) e in modo fluido
    durante l'inferenza, non restare a 0 fino al termine. faster-whisper su clip
    brevi emette i segmenti in blocco alla fine, quindi serve il poller a tempo."""
    import time
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("TRASCRIZIONE_MOCK", raising=False)
    import trascrizione.config as cfg
    importlib.reload(cfg)
    from trascrizione.core import hardware, models, asr
    for m in (hardware, models, asr):
        importlib.reload(m)

    # cartella modello fittizia, cosi' resolve_path la trova
    (cfg.ASR_DIR / "m").mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(asr, "_POLL", 0.02)

    class FakeSeg:
        def __init__(self, end, text):
            self.end = end
            self.text = text

    class FakeInfo:
        duration = 10.0
        language = "it"

    class FakeModel:
        def __init__(self, *a, **k):
            time.sleep(0.1)  # simula il caricamento lento del modello

        def transcribe(self, *a, **k):
            def gen():
                for end in (5.0, 10.0):
                    time.sleep(0.1)  # i segmenti arrivano in blocco verso la fine
                    yield FakeSeg(end, "x ")
            return gen(), FakeInfo()

    import faster_whisper
    monkeypatch.setattr(faster_whisper, "WhisperModel", FakeModel)

    seen = []
    out = asr.transcribe("clip.ogg", "m", "auto", "", lambda f, _m: seen.append(f))
    assert out["text"].strip()
    assert seen[0] < 0.2, f"nessun feedback iniziale durante il load: {seen}"
    assert any(0.1 < f < 0.99 for f in seen), f"progresso non fluido: {seen}"
    assert seen[-1] == 1.0
