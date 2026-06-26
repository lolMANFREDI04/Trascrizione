def test_catalog_has_both_kinds():
    from trascrizione.core import models
    assert models.CATALOG["asr"] and models.CATALOG["llm"]


def test_model_id_roundtrip():
    from trascrizione.core import models
    mid = models.model_id("Systran/faster-whisper-small")
    assert mid == "Systran__faster-whisper-small"
    assert models.repo_from_id(mid) == "Systran/faster-whisper-small"


def test_installed_and_delete(data_dir):
    from trascrizione import config
    from trascrizione.core import models
    d = config.ASR_DIR / "Systran__faster-whisper-small"
    d.mkdir(parents=True)
    (d / "model.bin").write_bytes(b"0" * 2048)
    items = models.list_installed("asr")
    assert items and items[0]["size_bytes"] >= 2048
    assert items[0]["name"] == "Systran/faster-whisper-small"
    assert models.is_installed("Systran__faster-whisper-small", "asr")
    assert models.delete("Systran__faster-whisper-small", "asr") is True
    assert models.list_installed("asr") == []


def test_catalog_installed_flag(data_dir):
    from trascrizione import config
    from trascrizione.core import models
    (config.LLM_DIR / "bartowski__Qwen2.5-1.5B-Instruct-GGUF").mkdir(parents=True)
    cat = models.catalog("llm")
    flagged = {m["repo_id"]: m["installed"] for m in cat}
    assert flagged["bartowski/Qwen2.5-1.5B-Instruct-GGUF"] is True
    assert flagged["bartowski/Qwen2.5-3B-Instruct-GGUF"] is False
