(() => {
  if (window.__MAKO_RESEARCH_HUD_MOUNTED__) return;
  window.__MAKO_RESEARCH_HUD_MOUNTED__ = true;

  const host = document.createElement("div");
  host.id = "mako-research-hud-host";
  const shadow = host.attachShadow({ mode: "open" });

  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = chrome.runtime.getURL("hud.css");
  shadow.appendChild(link);

  const card = document.createElement("section");
  card.className = "mako-hud-card";
  card.setAttribute("aria-label", "Mako Research HUD");

  const header = document.createElement("div");
  header.className = "mako-hud-header";
  const brand = document.createElement("div");
  brand.className = "mako-hud-brand";
  const dot = document.createElement("span");
  dot.className = "mako-hud-dot";
  const titleEl = document.createElement("span");
  titleEl.className = "mako-hud-title";
  titleEl.textContent = "Mako Research HUD";
  brand.appendChild(dot);
  brand.appendChild(titleEl);

  const toggleBtn = document.createElement("button");
  toggleBtn.className = "mako-hud-toggle";
  toggleBtn.type = "button";
  toggleBtn.textContent = "Recolher";
  toggleBtn.addEventListener("click", () => {
    const collapsed = card.classList.toggle("collapsed");
    toggleBtn.textContent = collapsed ? "Abrir HUD" : "Recolher";
  });

  header.appendChild(brand);
  header.appendChild(toggleBtn);
  card.appendChild(header);

  const body = document.createElement("div");
  body.className = "mako-hud-body";

  const topRow = document.createElement("div");
  topRow.className = "mako-hud-row";
  const timerEl = document.createElement("span");
  timerEl.className = "mako-hud-mono";
  timerEl.textContent = "00:00 / 00:00";
  const phaseEl = document.createElement("span");
  phaseEl.className = "mako-hud-badge";
  phaseEl.textContent = "idle";
  topRow.appendChild(timerEl);
  topRow.appendChild(phaseEl);

  const goalBox = document.createElement("div");
  goalBox.className = "mako-hud-goal";
  const urlEl = document.createElement("div");
  urlEl.className = "mako-hud-url";
  urlEl.textContent = location.href;
  const goalText = document.createElement("div");
  goalText.textContent = "Aguardando objetivo de leitura...";
  goalBox.appendChild(urlEl);
  goalBox.appendChild(goalText);

  const feedEl = document.createElement("div");
  feedEl.className = "mako-hud-feed";

  const footer = document.createElement("div");
  footer.className = "mako-hud-footer";
  const sandboxEl = document.createElement("span");
  sandboxEl.textContent = "Sandbox: idle";
  const gearEl = document.createElement("span");
  gearEl.className = "mako-hud-gear";
  gearEl.textContent = "Moderado";
  footer.appendChild(sandboxEl);
  footer.appendChild(gearEl);

  body.appendChild(topRow);
  body.appendChild(goalBox);
  body.appendChild(feedEl);
  body.appendChild(footer);
  card.appendChild(body);
  shadow.appendChild(card);

  const mount = () => {
    if (document.documentElement && !document.getElementById("mako-research-hud-host")) {
      document.documentElement.appendChild(host);
    }
  };
  mount();

  function fmtTime(sec) {
    const s = Math.max(0, Math.floor(Number(sec) || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return h > 0 ? `${pad(h)}:${pad(m)}:${pad(r)}` : `${pad(m)}:${pad(r)}`;
  }

  function renderState(st) {
    if (!st || typeof st !== "object") return;
    titleEl.textContent = st.mission_title || "Mako Research HUD";
    timerEl.textContent = `${fmtTime(st.elapsed_s)} / ${fmtTime(st.total_s)}`;
    phaseEl.textContent = st.phase || "idle";
    urlEl.textContent = st.current_url || location.href;
    goalText.textContent = st.reading_goal || "Leitura técnica ativa";
    const sb = st.sandbox_status || "idle";
    sandboxEl.textContent = st.sandbox_detail ? `Sandbox: ${sb} · ${st.sandbox_detail}` : `Sandbox: ${sb}`;
    const tabsInfo = typeof st.tabs_open === "number" ? ` · ${st.tabs_open}/${st.max_tabs || 2} abas` : "";
    gearEl.textContent = `${st.gamesense_gear || "Moderado"}${tabsInfo}`;

    feedEl.textContent = "";
    const notes = Array.isArray(st.notes) ? st.notes.slice(-6) : [];
    for (const n of notes) {
      const item = document.createElement("div");
      item.className = "mako-hud-note";
      const ts = document.createElement("span");
      ts.className = "mako-hud-note-ts";
      ts.textContent = (n && n.ts) ? `[${n.ts}]` : "";
      const txt = document.createElement("span");
      txt.textContent = (n && n.text) ? String(n.text) : String(n || "");
      item.appendChild(ts);
      item.appendChild(txt);
      feedEl.appendChild(item);
    }
  }

  let wsUrl = "ws://127.0.0.1:18765/hud";
  async function loadConfigAndConnect() {
    try {
      const resp = await fetch(chrome.runtime.getURL("hud_config.json"));
      if (resp.ok) {
        const cfg = await resp.json();
        if (cfg && typeof cfg.ws_url === "string" && cfg.ws_url.startsWith("ws://127.0.0.1:")) {
          wsUrl = cfg.ws_url;
        }
      }
    } catch (_) {}
    connectWS();
  }

  function connectWS() {
    let ws;
    try {
      ws = new WebSocket(wsUrl);
    } catch (_) {
      setTimeout(connectWS, 1500);
      return;
    }
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg && msg.type === "hud_state" && msg.state) {
          renderState(msg.state);
        }
      } catch (_) {}
    };
    ws.onclose = () => {
      setTimeout(connectWS, 1500);
    };
    ws.onerror = () => {
      try { ws.close(); } catch (_) {}
    };
  }

  loadConfigAndConnect();
})();
