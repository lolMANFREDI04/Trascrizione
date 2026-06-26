"""Fixture condivise: cartella dati temporanea isolata per ogni test."""
import importlib

import pytest


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """Reindirizza LOCALAPPDATA su una tmp dir e ricarica config su di essa."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    import trascrizione.config as cfg
    importlib.reload(cfg)
    cfg.ensure_dirs()
    return cfg.DATA_DIR
