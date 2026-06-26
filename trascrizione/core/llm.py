"""Motore di rielaborazione testo basato su llama-cpp-python (modelli GGUF).

Legge il testo grezzo e lo riformatta secondo il prompt di sistema. In modalita'
MOCK restituisce il testo con un prefisso, senza caricare alcun modello.
"""
import glob
import os

from trascrizione import config
from trascrizione.core import hardware, models


def _gguf_path(model_id: str) -> str:
    folder = models.resolve_path(model_id, "llm")
    if folder is None:
        raise FileNotFoundError(f"Modello LLM non installato: {model_id}")
    files = glob.glob(os.path.join(str(folder), "**", "*.gguf"), recursive=True)
    if not files:
        raise FileNotFoundError(f"Nessun file GGUF in {folder}")
    return files[0]


def rework(text: str, system_prompt: str, model_id: str, progress_cb=None) -> str:
    if config.MOCK:
        if progress_cb:
            progress_cb(1.0, "Rielaborazione mock completata")
        return f"[RIELABORATO]\n{text}"

    if progress_cb:
        progress_cb(0.1, "Caricamento modello...")
    from llama_cpp import Llama
    n_gpu_layers = -1 if hardware.probe().get("cuda") else 0
    llm = Llama(model_path=_gguf_path(model_id), n_ctx=8192,
                n_gpu_layers=n_gpu_layers, verbose=False)
    if progress_cb:
        progress_cb(0.4, "Rielaborazione in corso...")
    resp = llm.create_chat_completion(messages=[
        {"role": "system", "content": system_prompt or
         "Riformatta e correggi il testo trascritto mantenendone il significato."},
        {"role": "user", "content": text},
    ])
    if progress_cb:
        progress_cb(1.0, "Rielaborazione completata")
    return resp["choices"][0]["message"]["content"].strip()
