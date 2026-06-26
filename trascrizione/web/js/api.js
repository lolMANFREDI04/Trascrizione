/* Scorciatoia condivisa per document.getElementById (usata da tutte le pagine). */
const $ = (id) => document.getElementById(id);

/* Client REST + SSE verso il backend FastAPI locale. */
const api = {
  async _req(method, path, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).detail || detail; } catch (_) {}
      throw new Error(detail);
    }
    return res.status === 204 ? null : res.json();
  },
  get(path) { return this._req("GET", path); },
  post(path, body) { return this._req("POST", path, body); },
  put(path, body) { return this._req("PUT", path, body); },
  del(path) { return this._req("DELETE", path); },

  /* Sottoscrive lo stream SSE di un job. onMsg riceve {frac,msg,result,error,done}. */
  sse(jobId, onMsg) {
    return new Promise((resolve, reject) => {
      const src = new EventSource(`/api/events/${jobId}`);
      src.onmessage = (ev) => {
        const data = JSON.parse(ev.data);
        onMsg(data);
        if (data.error) { src.close(); reject(new Error(data.error)); }
        else if (data.done) { src.close(); resolve(data.result); }
      };
      src.onerror = () => { src.close(); reject(new Error("Connessione persa.")); };
    });
  },
};

/* ---- tema condiviso tra le pagine ---- */
const theme = {
  apply(name) {
    document.documentElement.setAttribute("data-theme", name);
    localStorage.setItem("trascrizione-theme", name);
  },
  init() {
    const saved = localStorage.getItem("trascrizione-theme") || "dark";
    this.apply(saved);
    return saved;
  },
  toggle() {
    const next =
      document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    this.apply(next);
    api.put("/api/settings", { theme: next }).catch(() => {});
    return next;
  },
};

/* ---- toast minimale ---- */
function toast(message, kind = "info") {
  let host = document.querySelector(".toast-host");
  if (!host) {
    host = document.createElement("div");
    host.className = "toast-host";
    document.body.appendChild(host);
  }
  const el = document.createElement("div");
  el.className = `toast toast--${kind}`;
  el.textContent = message;
  host.appendChild(el);
  setTimeout(() => el.classList.add("is-out"), 2600);
  setTimeout(() => el.remove(), 3000);
}
