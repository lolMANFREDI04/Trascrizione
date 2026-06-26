import importlib


def test_mock_flag_reads_env(monkeypatch):
    monkeypatch.setenv("TRASCRIZIONE_MOCK", "1")
    import trascrizione.config as cfg
    importlib.reload(cfg)
    assert cfg.MOCK is True
    monkeypatch.setenv("TRASCRIZIONE_MOCK", "0")
    importlib.reload(cfg)
    assert cfg.MOCK is False


def test_supported_ext_includes_common():
    import trascrizione.config as cfg
    importlib.reload(cfg)
    assert {".mp3", ".wav", ".m4a", ".flac", ".ogg"} <= cfg.SUPPORTED_AUDIO_EXT


def test_languages_have_auto_and_italian():
    import trascrizione.config as cfg
    assert cfg.LANGUAGES["auto"] and cfg.LANGUAGES["it"] == "Italiano"
