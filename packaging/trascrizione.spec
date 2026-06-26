# -*- mode: python ; coding: utf-8 -*-
"""Spec PyInstaller per l'app Trascrizione (build one-folder, finestra nativa).

I modelli NON sono inclusi: vengono scaricati a runtime nella cartella dati utente.
Eseguire dalla root del repo:  pyinstaller packaging/trascrizione.spec --noconfirm
"""
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = os.path.abspath(os.getcwd())
WEB = os.path.join(ROOT, "trascrizione", "web")

datas = [(WEB, "trascrizione/web")]
binaries = []
hiddenimports = ["trascrizione", "trascrizione.app.main"]

# Pacchetti con dati/binari nativi da raccogliere interamente.
for pkg in (
    "uvicorn", "fastapi", "starlette", "pydantic", "pydantic_core", "anyio",
    "huggingface_hub", "faster_whisper", "ctranslate2", "llama_cpp", "webview",
    "av", "onnxruntime", "tokenizers",
):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception as exc:  # pacchetto assente: si salta
        print(f"[spec] collect_all('{pkg}') saltato: {exc}")

hiddenimports += collect_submodules("uvicorn")

block_cipher = None

a = Analysis(
    [os.path.join(ROOT, "run_app.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "playwright"],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Trascrizione",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,            # app a finestra, niente console
    disable_windowed_traceback=False,
    icon=os.path.join(ROOT, "packaging", "icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Trascrizione",
)
