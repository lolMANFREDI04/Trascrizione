"""Rilevamento specifiche macchina e valutazione compatibilita' di un modello.

`probe()` raccoglie CPU/RAM/GPU/VRAM. `assess()` confronta il fabbisogno stimato
di un modello con le risorse disponibili e restituisce un verdetto
(ok / tight / insufficient) con il device consigliato (gpu / cpu / none).
"""
import platform

import psutil

_GB = 1024 ** 3


def _detect_gpus() -> list:
    """GPU NVIDIA via NVML. Lista vuota se assente o driver non disponibili."""
    try:
        import pynvml
        pynvml.nvmlInit()
    except Exception:
        return []
    gpus = []
    try:
        for i in range(pynvml.nvmlDeviceGetCount()):
            h = pynvml.nvmlDeviceGetHandleByIndex(i)
            mem = pynvml.nvmlDeviceGetMemoryInfo(h)
            name = pynvml.nvmlDeviceGetName(h)
            if isinstance(name, bytes):
                name = name.decode("utf-8", "replace")
            gpus.append({
                "name": name,
                "vram_total_gb": round(mem.total / _GB, 1),
                "vram_free_gb": round(mem.free / _GB, 1),
            })
    except Exception:
        pass
    finally:
        try:
            pynvml.nvmlShutdown()
        except Exception:
            pass
    return gpus


def probe() -> dict:
    vm = psutil.virtual_memory()
    gpus = _detect_gpus()
    return {
        "cpu": {
            "name": platform.processor() or platform.machine() or "CPU sconosciuta",
            "cores": psutil.cpu_count(logical=True) or 0,
        },
        "ram_total_gb": round(vm.total / _GB, 1),
        "ram_avail_gb": round(vm.available / _GB, 1),
        "gpus": gpus,
        "cuda": bool(gpus),
    }


def estimate_requirement(size_bytes: int, kind: str) -> float:
    """Fabbisogno di memoria stimato in GB a partire dal peso dei file."""
    size_gb = size_bytes / _GB
    if kind == "llm":          # GGUF: il file e' quasi tutta la RAM + KV cache
        return round(size_gb * 1.1 + 0.5, 2)
    return round(size_gb * 1.2 + 1.0, 2)  # ASR CT2: pesi + working set


def assess(size_bytes: int, kind: str, hw: dict) -> dict:
    required = estimate_requirement(size_bytes, kind)
    best_vram = max((g["vram_free_gb"] for g in hw.get("gpus", [])), default=0.0)
    ram = hw.get("ram_avail_gb", 0.0)

    if hw.get("cuda") and best_vram >= required * 1.2:
        return _verdict("ok", "gpu", required, round(best_vram - required, 1),
                        "Gira su GPU (veloce).")
    if ram >= required * 1.2:
        return _verdict("ok", "cpu", required, round(ram - required, 1),
                        "Gira su CPU senza problemi.")
    if ram >= required:
        return _verdict("tight", "cpu", required, round(ram - required, 1),
                        "Gira su CPU ma al limite: potrebbe essere lento.")
    return _verdict("insufficient", "none", required, round(ram - required, 1),
                    "Risorse insufficienti per questo modello.")


def _verdict(verdict, device, required, headroom, message):
    return {
        "verdict": verdict,
        "device": device,
        "required_gb": required,
        "headroom_gb": headroom,
        "message": message,
    }
