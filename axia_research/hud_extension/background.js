// Mako Chrome Companion — Service Worker anti-travamento (Manifest V3)
// Conecta ao backend local da Mako via WebSocket (127.0.0.1) e executa
// comandos rápidos e não-bloqueantes no Chrome real do usuário.

let ws = null;
let wsUrl = "ws://127.0.0.1:18765/hud";
let reconnectDelayMs = 1000;
let userPaused = false;
let lastState = null;

async function resolveWsUrl() {
  try {
    const stored = await chrome.storage.local.get(["mako_ws_url", "mako_paused"]);
    if (typeof stored.mako_paused === "boolean") userPaused = stored.mako_paused;
    if (stored.mako_ws_url && String(stored.mako_ws_url).startsWith("ws://127.0.0.1:")) {
      wsUrl = String(stored.mako_ws_url);
      return wsUrl;
    }
  } catch (_) {}
  try {
    const resp = await fetch(chrome.runtime.getURL("hud_config.json"));
    if (resp.ok) {
      const cfg = await resp.json();
      if (cfg && typeof cfg.ws_url === "string" && cfg.ws_url.startsWith("ws://127.0.0.1:")) {
        wsUrl = cfg.ws_url;
      }
    }
  } catch (_) {}
  return wsUrl;
}

function sendWS(obj) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(obj));
  }
}

function withTimeout(promise, ms, label) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`timeout(${ms}ms) em ${label}`)), ms);
    promise.then(
      (v) => { clearTimeout(timer); resolve(v); },
      (e) => { clearTimeout(timer); reject(e); }
    );
  });
}

async function getTargetTab(tabId) {
  if (typeof tabId === "number") {
    return await chrome.tabs.get(tabId);
  }
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tabs && tabs.length) return tabs[0];
  const all = await chrome.tabs.query({});
  return all[0] || null;
}

async function execInTab(tabId, action, params, timeoutMs) {
  const fn = (act, prm) => {
    const MAX_TEXT = 48000;
    const vis = (el) => {
      if (!el) return false;
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    };
    const findEl = (p) => {
      if (p.selector) {
        try {
          const el = document.querySelector(p.selector);
          if (el) return el;
        } catch (_) {}
      }
      if (p.text) {
        const needle = String(p.text).trim().toLowerCase();
        const nodes = document.querySelectorAll("button, a, [role='button'], input, textarea, label");
        for (const n of nodes) {
          const label = (n.innerText || n.getAttribute("aria-label") || n.getAttribute("placeholder") || "").trim().toLowerCase();
          if (label && label.includes(needle) && vis(n)) return n;
        }
      }
      return null;
    };

    if (act === "read_page") {
      const title = document.title || "";
      const text = ((document.body && document.body.innerText) || "").slice(0, MAX_TEXT);
      const links = Array.from(document.querySelectorAll("a[href]")).slice(0, 30).map((a) => ({
        text: (a.innerText || "").trim().slice(0, 120),
        href: a.href,
      }));
      return { ok: true, url: location.href, title, text, links, truncated: text.length >= MAX_TEXT };
    }
    if (act === "click") {
      const el = findEl(prm || {});
      if (!el) return { ok: false, erro: "elemento não encontrado para click" };
      el.scrollIntoView({ block: "center", behavior: "instant" });
      el.click();
      return { ok: true, clicked: el.tagName.toLowerCase(), text: (el.innerText || "").slice(0, 80) };
    }
    if (act === "type") {
      const el = findEl(prm || {});
      if (!el) return { ok: false, erro: "campo não encontrado para type" };
      el.focus();
      const val = String((prm && prm.value) || "");
      const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
      if (setter) setter.call(el, val);
      else el.value = val;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
      return { ok: true, typed_len: val.length };
    }
    if (act === "scroll") {
      const dy = Number((prm && prm.dy) || 600);
      window.scrollBy({ top: dy, behavior: "instant" });
      return { ok: true, scrollY: window.scrollY };
    }
    return { ok: false, erro: `ação desconhecida: ${act}` };
  };

  const results = await withTimeout(
    chrome.scripting.executeScript({ target: { tabId }, func: fn, args: [action, params || {}] }),
    timeoutMs,
    action
  );
  return (results && results[0] && results[0].result) || { ok: false, erro: "sem resultado do script" };
}

async function handleExtensionCommand(msg) {
  const reqId = msg.req_id || "";
  const action = String(msg.action || "");
  const params = msg.params || {};
  const timeoutMs = Math.max(800, Math.min(Number(msg.timeout_ms) || 4000, 8000));

  if (userPaused) {
    sendWS({ type: "extension_result", req_id: reqId, ok: false, erro: "Pausado pelo usuário" });
    return;
  }

  try {
    let out;
    if (action === "list_tabs") {
      const tabs = await withTimeout(chrome.tabs.query({}), timeoutMs, "list_tabs");
      out = {
        ok: true,
        tabs: tabs.map((t) => ({ id: t.id, title: t.title || "", url: t.url || "", active: Boolean(t.active) })),
      };
    } else if (action === "open_tab" || action === "navigate") {
      const url = String(params.url || "about:blank");
      if (!/^https?:\/\//i.test(url)) {
        out = { ok: false, erro: "URL deve iniciar com http:// ou https://" };
      } else if (action === "open_tab") {
        const tab = await withTimeout(chrome.tabs.create({ url, active: false }), timeoutMs, "open_tab");
        out = { ok: true, tab_id: tab.id, url };
      } else {
        const tab = await getTargetTab(params.tab_id);
        if (!tab) out = { ok: false, erro: "nenhuma aba ativa" };
        else {
          await withTimeout(chrome.tabs.update(tab.id, { url }), timeoutMs, "navigate");
          out = { ok: true, tab_id: tab.id, url };
        }
      }
    } else {
      const tab = await getTargetTab(params.tab_id);
      if (!tab || !tab.id) {
        out = { ok: false, erro: "nenhuma aba disponível" };
      } else {
        out = await execInTab(tab.id, action, params, timeoutMs);
      }
    }
    sendWS({ type: "extension_result", req_id: reqId, ...out });
  } catch (err) {
    sendWS({ type: "extension_result", req_id: reqId, ok: false, erro: String(err && err.message || err) });
  }
}

async function connectLoop() {
  await resolveWsUrl();
  try {
    ws = new WebSocket(wsUrl);
  } catch (_) {
    scheduleReconnect();
    return;
  }
  ws.onopen = () => {
    reconnectDelayMs = 1000;
    sendWS({ type: "extension_hello", version: "0.7.0", brand: "Mako Chrome Companion" });
  };
  ws.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (!msg || typeof msg !== "object") return;
      if (msg.type === "hud_state") {
        lastState = msg.state;
      } else if (msg.type === "extension_cmd") {
        handleExtensionCommand(msg);
      }
    } catch (_) {}
  };
  ws.onclose = () => {
    ws = null;
    scheduleReconnect();
  };
  ws.onerror = () => {
    try { ws.close(); } catch (_) {}
  };
}

function scheduleReconnect() {
  const wait = reconnectDelayMs;
  reconnectDelayMs = Math.min(reconnectDelayMs * 1.5, 8000);
  setTimeout(connectLoop, wait);
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || typeof msg !== "object") return;
  if (msg.type === "popup_status") {
    sendResponse({
      connected: Boolean(ws && ws.readyState === WebSocket.OPEN),
      ws_url: wsUrl,
      paused: userPaused,
      state: lastState,
    });
    return true;
  }
  if (msg.type === "popup_toggle_pause") {
    userPaused = !userPaused;
    chrome.storage.local.set({ mako_paused: userPaused });
    sendWS({ type: "user_pause_toggle", paused: userPaused });
    sendResponse({ paused: userPaused });
    return true;
  }
  if (msg.type === "popup_set_ws" && typeof msg.ws_url === "string" && msg.ws_url.startsWith("ws://127.0.0.1:")) {
    wsUrl = msg.ws_url;
    chrome.storage.local.set({ mako_ws_url: wsUrl });
    if (ws) { try { ws.close(); } catch (_) {} }
    connectLoop();
    sendResponse({ ok: true, ws_url: wsUrl });
    return true;
  }
});

connectLoop();
