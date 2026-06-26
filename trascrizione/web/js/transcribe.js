/* Logica della pagina di trascrizione. */
const state = { audioPath: null, asrModels: [], llmModels: [] };

const $ = (id) => document.getElementById(id);

document.addEventListener("DOMContentLoaded", init);

async function init() {
  theme.init();
  $("themeToggle").addEventListener("click", () => theme.toggle());

  await Promise.all([loadLanguages(), loadModels(), loadPrompts()]);
  wireFilePicker();
  wireActions();
  refreshButtons();
}

/* ------------------------------- caricamento ------------------------------ */
async function loadLanguages() {
  const langs = await api.get("/api/languages");
  const sel = $("language");
  const settings = await api.get("/api/settings");
  sel.innerHTML = "";
  for (const [code, label] of Object.entries(langs)) {
    const o = document.createElement("option");
    o.value = code; o.textContent = label;
    if (code === settings.default_language) o.selected = true;
    sel.appendChild(o);
  }
}

function fillModelSelect(sel, items, emptyLabel) {
  sel.innerHTML = "";
  if (!items.length) {
    const o = document.createElement("option");
    o.value = ""; o.textContent = emptyLabel;
    sel.appendChild(o);
    sel.disabled = true;
    return;
  }
  sel.disabled = false;
  for (const m of items) {
    const o = document.createElement("option");
    o.value = m.id; o.textContent = m.name;
    sel.appendChild(o);
  }
}

async function loadModels() {
  const [asr, llm] = await Promise.all([
    api.get("/api/models?kind=asr"),
    api.get("/api/models?kind=llm"),
  ]);
  state.asrModels = asr.installed;
  state.llmModels = llm.installed;
  fillModelSelect($("asrModel"), asr.installed, "Nessun modello installato");
  fillModelSelect($("llmModel"), llm.installed, "Nessun modello installato");
}

async function loadPrompts() {
  await fillPromptSelect("asr", $("asrPromptSelect"), $("asrPromptText"));
  await fillPromptSelect("rework", $("reworkPromptSelect"), $("reworkPromptText"));
}

async function fillPromptSelect(kind, sel, textarea) {
  const prompts = await api.get(`/api/prompts?kind=${kind}`);
  sel.innerHTML = '<option value="">Nessun prompt</option>';
  for (const p of prompts) {
    const o = document.createElement("option");
    o.value = p.id; o.textContent = p.name; o.dataset.text = p.text;
    sel.appendChild(o);
  }
  sel.addEventListener("change", () => {
    const opt = sel.selectedOptions[0];
    if (opt && opt.dataset.text !== undefined) textarea.value = opt.dataset.text;
  });
}

/* ------------------------------- file picker ------------------------------ */
function wireFilePicker() {
  const dz = $("dropzone");
  dz.addEventListener("click", pickAudio);
  dz.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pickAudio(); }
  });
  dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("is-over"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("is-over"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault(); dz.classList.remove("is-over");
    const f = e.dataTransfer.files[0];
    if (f && f.path) setAudio(f.path);       // webview espone il path reale
    else if (f) toast("Clicca per selezionare il file dal disco.", "info");
  });
}

async function pickAudio() {
  try {
    const res = await api.get("/api/pick-audio");
    if (res && res.path) setAudio(res.path);
  } catch (_) {
    toast("Selezione file non disponibile in questa modalita'.", "error");
  }
}

function setAudio(path) {
  state.audioPath = path;
  $("fileName").textContent = path.split(/[\\/]/).pop();
  $("fileHint").textContent = "Pronto per la trascrizione";
  refreshButtons();
}

/* --------------------------------- azioni --------------------------------- */
function wireActions() {
  $("btnTranscribe").addEventListener("click", runTranscribe);
  $("btnRework").addEventListener("click", runRework);
  $("asrModel").addEventListener("change", refreshButtons);
  $("llmModel").addEventListener("change", refreshButtons);
  $("rawText").addEventListener("input", () => { updateRawStats(); refreshButtons(); });
  $("btnCopyRaw").addEventListener("click", () => copy($("rawText").value));
  $("btnCopyRework").addEventListener("click", () => copy($("reworkText").value));
  $("btnSaveRaw").addEventListener("click", () => save($("rawText").value, "trascrizione.txt"));
  $("btnSaveRework").addEventListener("click", () => save($("reworkText").value, "trascrizione-rielaborata.txt"));
}

function refreshButtons() {
  $("btnTranscribe").disabled = !(state.audioPath && $("asrModel").value);
  const hasRaw = $("rawText").value.trim().length > 0;
  $("btnRework").disabled = !(hasRaw && $("llmModel").value);
}

async function runTranscribe() {
  setProgress("Raw", true, 0, "Avvio...");
  $("btnTranscribe").disabled = true;
  $("rawBadge").textContent = "in corso";
  try {
    const { job_id } = await api.post("/api/transcribe", {
      path: state.audioPath,
      model_id: $("asrModel").value,
      language: $("language").value,
      initial_prompt: $("asrPromptText").value,
    });
    const result = await api.sse(job_id, (d) => setProgress("Raw", true, d.frac, d.msg));
    $("rawText").value = result.text;
    $("statLang").textContent = result.language || "-";
    $("statDur").textContent = result.duration ? `${result.duration.toFixed(1)} s` : "-";
    $("rawStats").hidden = false;
    updateRawStats();
    $("rawBadge").textContent = "pronta";
    toast("Trascrizione completata.", "ok");
  } catch (err) {
    $("rawBadge").textContent = "errore";
    toast("Errore: " + err.message, "error");
  } finally {
    setProgress("Raw", false);
    refreshButtons();
  }
}

async function runRework() {
  setProgress("Rework", true, 0, "Avvio...");
  $("btnRework").disabled = true;
  $("reworkBadge").textContent = "in corso";
  try {
    const { job_id } = await api.post("/api/rework", {
      text: $("rawText").value,
      model_id: $("llmModel").value,
      system_prompt: $("reworkPromptText").value,
    });
    const result = await api.sse(job_id, (d) => setProgress("Rework", true, d.frac, d.msg));
    $("reworkText").value = result.text;
    $("reworkBadge").textContent = "pronto";
    toast("Rielaborazione completata.", "ok");
  } catch (err) {
    $("reworkBadge").textContent = "errore";
    toast("Errore: " + err.message, "error");
  } finally {
    setProgress("Rework", false);
    refreshButtons();
  }
}

/* --------------------------------- helper --------------------------------- */
function setProgress(which, active, frac = 0, msg = "") {
  const box = $("prog" + which);
  box.classList.toggle("is-active", active);
  if (active) {
    $("prog" + which + "Fill").style.width = Math.round(frac * 100) + "%";
    $("prog" + which + "Pct").textContent = Math.round(frac * 100) + "%";
    if (msg) $("prog" + which + "Msg").textContent = msg;
  }
}

function updateRawStats() {
  $("statChars").textContent = $("rawText").value.length;
  $("rawBadge").textContent = $("rawText").value.trim() ? "pronta" : "vuota";
}

async function copy(text) {
  if (!text.trim()) return toast("Niente da copiare.", "info");
  try { await navigator.clipboard.writeText(text); toast("Copiato.", "ok"); }
  catch (_) { toast("Copia non riuscita.", "error"); }
}

async function save(text, name) {
  if (!text.trim()) return toast("Niente da salvare.", "info");
  try {
    const res = await api.post("/api/save-txt", { content: text, suggested_name: name });
    if (res && res.saved_path) toast("Salvato: " + res.saved_path.split(/[\\/]/).pop(), "ok");
  } catch (err) { toast("Salvataggio non riuscito: " + err.message, "error"); }
}
