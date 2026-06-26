"""Test E2E delle pagine con Playwright: flusso, assenza di overflow, screenshot."""
import pathlib

import pytest

SHOTS = pathlib.Path(__file__).parent / "screenshots"
SHOTS.mkdir(exist_ok=True)

OVERFLOW_JS = """() => {
  const d = document.documentElement;
  return d.scrollWidth - d.clientWidth;
}"""


def _assert_no_overflow(page):
    overflow = page.evaluate(OVERFLOW_JS)
    assert overflow <= 1, f"overflow orizzontale di {overflow}px"


def test_transcribe_flow_and_layout(page, server):
    page.set_viewport_size({"width": 1280, "height": 820})
    page.goto(f"{server}/index.html")
    page.wait_for_selector("#asrModel option[value='Systran__faster-whisper-small']",
                           state="attached")

    _assert_no_overflow(page)

    # seleziona modello, file (mock), trascrivi
    page.select_option("#asrModel", "Systran__faster-whisper-small")
    page.click("#dropzone")
    page.wait_for_function("() => document.getElementById('fileName').textContent.includes('campione')")
    page.click("#btnTranscribe")
    page.wait_for_function("() => document.getElementById('rawText').value.trim().length > 0")
    assert page.input_value("#rawText").strip()

    # rielabora
    page.select_option("#llmModel", "bartowski__Qwen2.5-1.5B-Instruct-GGUF")
    page.click("#btnRework")
    page.wait_for_function("() => document.getElementById('reworkText').value.includes('RIELABORATO')")

    page.screenshot(path=str(SHOTS / "transcribe-1280.png"), full_page=True)

    # responsive stretto
    page.set_viewport_size({"width": 880, "height": 820})
    _assert_no_overflow(page)
    page.screenshot(path=str(SHOTS / "transcribe-880.png"), full_page=True)


def test_settings_tabs_and_assess(page, server):
    page.set_viewport_size({"width": 1280, "height": 820})
    page.goto(f"{server}/settings.html")
    page.wait_for_selector(".tab")
    _assert_no_overflow(page)

    for tab in ["scarica", "prompt", "hardware", "generale", "modelli"]:
        page.click(f".tab[data-tab='{tab}']")
        assert page.is_visible(f".tabpanel[data-panel='{tab}']")
        _assert_no_overflow(page)

    # analisi hardware su una card del catalogo
    page.click(".tab[data-tab='scarica']")
    page.wait_for_selector(".card")
    page.click(".card button:has-text('Analizza')")
    page.wait_for_selector(".card .badge")
    assert page.is_visible(".card .badge")
    page.screenshot(path=str(SHOTS / "settings-scarica.png"), full_page=True)


def test_prompt_modal_create(page, server):
    page.set_viewport_size({"width": 1280, "height": 820})
    page.goto(f"{server}/settings.html")
    page.click(".tab[data-tab='prompt']")
    page.click("#prNew")
    assert page.is_visible("#promptModal.is-open")
    page.fill("#pmName", "Test E2E")
    page.fill("#pmText", "Istruzioni di prova create dal test end-to-end.")
    page.click("#pmSave")
    page.wait_for_selector(".mrow:has-text('Test E2E')")
    assert page.is_visible(".mrow:has-text('Test E2E')")
    page.screenshot(path=str(SHOTS / "settings-prompt.png"), full_page=True)
