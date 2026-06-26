"""Entry point dell'app desktop.

Avvia il server FastAPI su una porta locale libera in un thread, attende che sia
pronto, apre la finestra nativa pywebview e collega i dialog di apertura/salvataggio
file nativi del sistema.
"""
import socket
import threading
import time

import uvicorn
import webview

from trascrizione import config
from trascrizione.app import server


def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _wait_ready(port: int, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.05)


_AUDIO_TYPES = (
    "Audio/Video (*.mp3;*.wav;*.m4a;*.flac;*.ogg;*.opus;*.aac;*.wma;*.mp4;*.webm)",
    "Tutti i file (*.*)",
)


def _make_dialogs(window):
    def open_audio():
        result = window.create_file_dialog(webview.OPEN_DIALOG, file_types=_AUDIO_TYPES)
        if not result:
            return None
        return result[0] if isinstance(result, (list, tuple)) else result

    def save_txt(content, suggested_name):
        path = window.create_file_dialog(webview.SAVE_DIALOG, save_filename=suggested_name)
        if not path:
            return None
        path = path if isinstance(path, str) else path[0]
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    return open_audio, save_txt


def main():
    config.ensure_dirs()
    port = _free_port()
    app = server.create_app()

    uv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    uv.install_signal_handlers = lambda: None
    threading.Thread(target=uv.run, daemon=True).start()
    _wait_ready(port)

    window = webview.create_window(
        "Trascrizione",
        f"http://127.0.0.1:{port}/index.html",
        width=1240, height=820, min_size=(900, 640),
    )
    server.set_dialogs(*_make_dialogs(window))
    webview.start()


if __name__ == "__main__":
    main()
