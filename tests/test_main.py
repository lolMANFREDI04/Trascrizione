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


def test_save_dialog_writes_file(tmp_path):
    from trascrizione.app import main
    target = tmp_path / "out.txt"
    win = _FakeWindow(save_result=str(target))
    _, save_txt = main._make_dialogs(win)
    saved = save_txt("contenuto di prova", "out.txt")
    assert saved == str(target)
    assert target.read_text(encoding="utf-8") == "contenuto di prova"
