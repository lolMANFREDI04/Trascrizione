/* Logica della pagina Impostazioni. */
const $ = (id) => document.getElementById(id);

/* piccolo helper DOM: el("div", {class:"x"}, [figli|stringhe]) */
function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on") && typeof v === "function")
      node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (v !== null && v !== undefined) node.setAttribute(k, v);
  }
  for (const c of [].concat(children))
    if (c != null) node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  return node;
}

const fmtSize = (b) => (b >= 1e9 ? (b / 1e9).toFixed(2) + " GB" : (b / 1e6).toFixed(0) + " MB");

let dlKind = "asr";
let prKind = "asr";
let editingId = null;

document.addEventListener("DOMContentLoaded", init);

async function init() {
  theme.init();
  $("themeToggle").addEventListener("click", () => { const t = theme.toggle(); $("genTheme").value = t; });
  wireTabs();
  wireDownloadTab();
  wirePromptTab();
  wireGeneralTab();
  await Promise.all([loadInstalled(), loadCatalog(), loadPrompts(), loadHardware(), loadGeneral()]);
}

/* --------------------------------- tabs ---------------------------------- */
function wireTabs() {
  document.querySelectorAll(".tab").forEach((t) =>
    t.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((x) => x.classList.remove("is-active"));
      document.querySelectorAll(".tabpanel").forEach((x) => x.classList.remove("is-active"));
      t.classList.add("is-active");
      document.querySelector(`.tabpanel[data-panel="${t.dataset.tab}"]`).classList.add("is-active");
    })
  );
}

/* ------------------------------ tab Modelli ------------------------------ */
async function loadInstalled() {
  for (const kind of ["asr", "llm"]) {
    const data = await api.get(`/api/models?kind=${kind}`);
    const host = $(kind + "Installed");
    host.innerHTML = "";
    if (!data.installed.length) {
      host.appendChild(el("div", { class: "empty", text: "Nessun modello installato." }));
    } else {
      for (const m of data.installed) host.appendChild(modelRow(m, kind));
    }
    fillDefaultSelect(kind, data.installed);
  }
}

function modelRow(m, kind) {
  return el("div", { class: "mrow" }, [
    el("span", { class: "mrow__name", text: m.name }),
    el("span", { class: "mrow__meta", text: fmtSize(m.size_bytes) }),
    el("button", {
      class: "btn btn--danger btn--sm", text: "Elimina",
      onclick: async () => {
        await api.del(`/api/models/${m.id}?kind=${kind}`);
        toast("Modello eliminato.", "ok");
        await Promise.all([loadInstalled(), loadCatalog()]);
      },
    }),
  ]);
}

async function fillDefaultSelect(kind, installed) {
  const sel = kind === "asr" ? $("defAsr") : $("defLlm");
  const settings = await api.get("/api/settings");
  const current = kind === "asr" ? settings.default_asr_model : settings.default_llm_model;
  sel.innerHTML = "";
  sel.appendChild(el("option", { value: "", text: "Nessuno" }));
  for (const m of installed) {
    const o = el("option", { value: m.id, text: m.name });
    if (m.id === current) o.selected = true;
    sel.appendChild(o);
  }
  sel.onchange = () =>
    api.put("/api/settings", kind === "asr"
      ? { default_asr_model: sel.value } : { default_llm_model: sel.value });
}

/* ------------------------------ tab Scarica ------------------------------ */
function wireDownloadTab() {
  $("dlKind").querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => {
      $("dlKind").querySelectorAll("button").forEach((x) => x.classList.remove("is-active"));
      b.classList.add("is-active");
      dlKind = b.dataset.kind;
      loadCatalog();
    })
  );
  $("dlSearchBtn").addEventListener("click", runSearch);
  $("dlSearch").addEventListener("keydown", (e) => { if (e.key === "Enter") runSearch(); });
}

async function loadCatalog() {
  const data = await api.get(`/api/models?kind=${dlKind}`);
  renderCards(data.catalog, true);
}

async function runSearch() {
  const q = $("dlSearch").value.trim();
  if (!q) return loadCatalog();
  const results = await api.get(`/api/models/search?kind=${dlKind}&q=${encodeURIComponent(q)}`);
  renderCards(results.map((r) => ({
    ...r, id: r.repo_id.replace(/\//g, "__"), kind: dlKind,
    approx_size_bytes: r.approx_size_bytes, note: `${(r.downloads || 0).toLocaleString()} download`,
    installed: false,
  })), false);
}

function renderCards(items, fromCatalog) {
  const host = $("dlCatalog");
  host.innerHTML = "";
  if (!items.length) {
    host.appendChild(el("div", { class: "empty", text: "Nessun risultato." }));
    return;
  }
  for (const m of items) host.appendChild(modelCard(m));
}

function modelCard(m) {
  const assessBox = el("div", { class: "assess-box", style: "display:none" });
  const foot = el("div", { class: "card__foot" });

  const sizeLabel = el("span", { class: "card__size",
    text: m.approx_size_bytes ? "~" + fmtSize(m.approx_size_bytes) : "dimensione da stimare" });

  const installBtn = el("button", {
    class: "btn btn--primary btn--sm", text: m.installed ? "Installato" : "Installa",
    disabled: m.installed ? "" : null,
    onclick: () => installModel(m, assessBox),
  });

  const assessBtn = el("button", {
    class: "btn btn--ghost btn--sm", text: "Analizza hardware",
    onclick: () => assessModel(m, assessBox),
  });

  foot.append(sizeLabel, assessBtn, installBtn);

  return el("div", { class: "card" }, [
    el("div", { class: "card__title", text: m.name || m.repo_id }),
    el("div", { class: "card__repo", text: m.repo_id }),
    el("div", { class: "card__note", text: m.note || "" }),
    foot,
    assessBox,
  ]);
}

async function assessModel(m, box) {
  box.style.display = "flex";
  box.innerHTML = "";
  box.appendChild(el("span", { class: "assess-box__msg", text: "Analisi in corso…" }));
  try {
    const r = await api.post("/api/models/assess", { repo_id: m.repo_id, kind: m.kind || dlKind });
    box.innerHTML = "";
    box.append(
      el("span", { class: `badge badge--${r.verdict}`, text: verdictLabel(r.verdict) }),
      el("span", { class: "assess-box__msg",
        text: `${r.message} Richiesti ~${r.required_gb} GB · dispositivo: ${deviceLabel(r.device)}.` }),
    );
  } catch (err) {
    box.innerHTML = "";
    box.appendChild(el("span", { class: "assess-box__msg", text: "Stima non riuscita: " + err.message }));
  }
}

async function installModel(m, box) {
  box.style.display = "flex";
  box.innerHTML = "";
  const fill = el("div", { class: "progress__fill" });
  const pct = el("span", { class: "progress__pct", text: "0%" });
  box.append(el("div", { class: "progress__row" }, [
    el("div", { class: "progress__track" }, [fill]), pct,
  ]));
  try {
    const { job_id } = await api.post("/api/models/download",
      { repo_id: m.repo_id, kind: m.kind || dlKind });
    await api.sse(job_id, (d) => {
      fill.style.width = Math.round(d.frac * 100) + "%";
      pct.textContent = Math.round(d.frac * 100) + "%";
    });
    toast("Modello installato.", "ok");
    await Promise.all([loadInstalled(), loadCatalog()]);
  } catch (err) {
    toast("Download non riuscito: " + err.message, "error");
  }
}

const verdictLabel = (v) => ({ ok: "Compatibile", tight: "Al limite", insufficient: "Insufficiente" }[v] || v);
const deviceLabel = (d) => ({ gpu: "GPU", cpu: "CPU", none: "nessuno" }[d] || d);

/* ------------------------------ tab Prompt ------------------------------- */
function wirePromptTab() {
  $("prKind").querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => {
      $("prKind").querySelectorAll("button").forEach((x) => x.classList.remove("is-active"));
      b.classList.add("is-active");
      prKind = b.dataset.kind;
      loadPrompts();
    })
  );
  $("prNew").addEventListener("click", () => openModal());
  $("pmCancel").addEventListener("click", closeModal);
  $("pmSave").addEventListener("click", savePrompt);
}

async function loadPrompts() {
  const prompts = await api.get(`/api/prompts?kind=${prKind}`);
  const host = $("prList");
  host.innerHTML = "";
  if (!prompts.length) {
    host.appendChild(el("div", { class: "empty", text: "Nessun prompt salvato. Creane uno con “+ Nuovo prompt”." }));
    return;
  }
  for (const p of prompts) host.appendChild(promptRow(p));
}

function promptRow(p) {
  return el("div", { class: "mrow" }, [
    el("div", { style: "min-width:0" }, [
      el("div", { class: "mrow__name", text: p.name }),
      el("div", { class: "spec__sub", text: p.text.slice(0, 70) + (p.text.length > 70 ? "…" : "") }),
    ]),
    el("div", { class: "panel__actions", style: "margin-left:auto" }, [
      el("button", { class: "btn btn--ghost btn--sm", text: "Modifica", onclick: () => openModal(p) }),
      el("button", {
        class: "btn btn--danger btn--sm", text: "Elimina",
        onclick: async () => { await api.del(`/api/prompts/${p.id}`); toast("Prompt eliminato.", "ok"); loadPrompts(); },
      }),
    ]),
  ]);
}

function openModal(p = null) {
  editingId = p ? p.id : null;
  $("pmTitle").textContent = p ? "Modifica prompt" : "Nuovo prompt";
  $("pmName").value = p ? p.name : "";
  $("pmText").value = p ? p.text : "";
  $("promptModal").classList.add("is-open");
  $("pmName").focus();
}
function closeModal() { $("promptModal").classList.remove("is-open"); }

async function savePrompt() {
  const name = $("pmName").value.trim();
  const text = $("pmText").value.trim();
  if (!name || !text) return toast("Inserisci nome e testo.", "error");
  const body = { kind: prKind, name, text };
  if (editingId) await api.put(`/api/prompts/${editingId}`, body);
  else await api.post("/api/prompts", body);
  closeModal();
  toast("Prompt salvato.", "ok");
  loadPrompts();
}

/* ------------------------------ tab Hardware ----------------------------- */
async function loadHardware() {
  const hw = await api.get("/api/hardware");
  const host = $("hwSpecs");
  host.innerHTML = "";
  host.append(
    spec("Processore", hw.cpu.name || "CPU", `${hw.cpu.cores} core logici`),
    spec("Memoria RAM", `${hw.ram_total_gb} GB`, `${hw.ram_avail_gb} GB disponibili`),
    spec("Scheda grafica",
      hw.gpus.length ? hw.gpus[0].name : "Nessuna GPU NVIDIA",
      hw.gpus.length ? `${hw.gpus[0].vram_free_gb}/${hw.gpus[0].vram_total_gb} GB VRAM liberi` : "Esecuzione su CPU"),
    spec("Accelerazione", hw.cuda ? "CUDA attiva" : "Solo CPU",
      hw.cuda ? "I modelli useranno la GPU" : "I modelli useranno la CPU"),
  );
}
function spec(label, value, sub) {
  return el("div", { class: "spec" }, [
    el("div", { class: "spec__label", text: label }),
    el("div", { class: "spec__value", text: value }),
    el("div", { class: "spec__sub", text: sub }),
  ]);
}

/* ------------------------------ tab Generale ----------------------------- */
async function wireGeneralTab() {
  $("genTheme").addEventListener("change", () => theme.apply($("genTheme").value));
  $("genLang").addEventListener("change", () =>
    api.put("/api/settings", { default_language: $("genLang").value }));
}
async function loadGeneral() {
  const [settings, langs] = await Promise.all([api.get("/api/settings"), api.get("/api/languages")]);
  $("genTheme").value = settings.theme;
  const sel = $("genLang");
  sel.innerHTML = "";
  for (const [code, label] of Object.entries(langs)) {
    const o = el("option", { value: code, text: label });
    if (code === settings.default_language) o.selected = true;
    sel.appendChild(o);
  }
  $("dataDir").textContent = "I modelli e le impostazioni sono salvati nella cartella dati locale dell'app.";
}
