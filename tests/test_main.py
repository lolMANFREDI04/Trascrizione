def test_free_port():
    from trascrizione.app import main
    port = main._free_port()
    assert isinstance(port, int) and 1024 < port < 65536


class _FakeWindow:
    """Finestra finta: registra le chiamate e restituisce path predefiniti."""
    def __init__(self, open_result=None, save_result=None):
        self.open_result = open_result
        self.save_result = save_result
    def create_file_dialog(self, *args, **kwargs):
        # SAVE_DIALOG passa save_filename; OPEN_DIALOG no
        return self.save_result if "save_filename" in kwargs else self.open_result


def test_open_dialog_returns_first_path():
    from trascrizione.app import main
    win = _FakeWindow(open_result=["C:/audio/a.mp3"])
    open_audio, _ = main._make_dialogs(win)
    assert open_audio() == "C:/audio/a.mp3"


def test_open_dialog_cancelled_returns_none():
    from trascrizione.app import main
    win = _FakeWindow(open_result=None)
    open_audio, _ = main._make_dialogs(win)
    assert open_audio() is None


def test_download_models_installs_base(tmp_path, monkeypatch):
    """La modalita' --download-models dell'installer scarica i 2 modelli base
    ed e' idempotente (salta quelli gia' presenti)."""
    import importlib
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("TRASCRIZIONE_MOCK", "1")
    import trascrizione.config as cfg
    importlib.reload(cfg)
    from trascrizione.core import models, hf_hub
    importlib.reload(models)
    importlib.reload(hf_hub)
    from trascrizione.app import main
    importlib.reload(main)

    assert main.download_models() is True
    assert models.is_installed("Systran__faster-whisper-small", "asr")
    assert models.is_installed("bartowski__Qwen2.5-1.5B-Instruct-GGUF", "llm")
    assert main.download_models() is True  # idempotente


def test_parse_extra_models():
    from trascrizione.app import main
    assert main._parse_extra(["Systran/faster-whisper-medium:asr", "bad", "a/b:llm"]) == [
        ("Systran/faster-whisper-medium", "asr"), ("a/b", "llm")]


def test_audio_filters_valid_for_pywebview():
    """create_file_dialog valida i filtri con webview.util.parse_file_type; la
    finestra finta dei test lo bypassa, quindi qui verifichiamo i filtri reali
    contro il parser vero (la barra `/` nella descrizione lo faceva fallire)."""
    from webview.util import parse_file_type
    from trascrizione.app import main
    for f in main._AUDIO_TYPES:
        parse_file_type(f)  # solleva ValueError se il filtro e' malformato


def test_save_dialog_writes_file(tmp_path):
    from trascrizione.app import main
    target = tmp_path / "out.txt"
    win = _FakeWindow(save_result=str(target))
    _, save_txt = main._make_dialogs(win)
    saved = save_txt("contenuto di prova", "out.txt")
    assert saved == str(target)
    assert target.read_text(encoding="utf-8") == "contenuto di prova"
