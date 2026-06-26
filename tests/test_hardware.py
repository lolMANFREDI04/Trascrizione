def test_assess_gpu_ok():
    from trascrizione.core import hardware
    hw = {"ram_total_gb": 16, "ram_avail_gb": 12,
          "gpus": [{"name": "RTX", "vram_total_gb": 12, "vram_free_gb": 11}],
          "cuda": True}
    r = hardware.assess(2_000_000_000, "asr", hw)
    assert r["verdict"] == "ok" and r["device"] == "gpu"


def test_assess_cpu_fallback():
    from trascrizione.core import hardware
    hw = {"ram_total_gb": 16, "ram_avail_gb": 12, "gpus": [], "cuda": False}
    r = hardware.assess(2_000_000_000, "asr", hw)
    assert r["verdict"] == "ok" and r["device"] == "cpu"


def test_assess_tight():
    from trascrizione.core import hardware
    hw = {"ram_total_gb": 8, "ram_avail_gb": 4.0, "gpus": [], "cuda": False}
    r = hardware.assess(3_200_000_000, "llm", hw)   # ~4.0 GB richiesti
    assert r["verdict"] == "tight" and r["device"] == "cpu"


def test_assess_insufficient():
    from trascrizione.core import hardware
    hw = {"ram_total_gb": 4, "ram_avail_gb": 2, "gpus": [], "cuda": False}
    r = hardware.assess(8_000_000_000, "llm", hw)
    assert r["verdict"] == "insufficient" and r["device"] == "none"


def test_probe_shape():
    from trascrizione.core import hardware
    hw = hardware.probe()
    assert "ram_total_gb" in hw and "gpus" in hw and isinstance(hw["cuda"], bool)
    assert hw["cpu"]["cores"] >= 1
