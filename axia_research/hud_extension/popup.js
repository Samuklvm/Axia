const stBadge = document.getElementById("stBadge");
const missionInfo = document.getElementById("missionInfo");
const wsInput = document.getElementById("wsInput");
const btnSave = document.getElementById("btnSave");
const btnPause = document.getElementById("btnPause");

function refresh() {
  chrome.runtime.sendMessage({ type: "popup_status" }, (res) => {
    if (!res) return;
    stBadge.textContent = res.connected ? "Conectado" : "Offline";
    wsInput.value = res.ws_url || "ws://127.0.0.1:18765/hud";
    btnPause.textContent = res.paused ? "Retomar Mako" : "Pausar Mako";
    if (res.state) {
      missionInfo.textContent = `${res.state.mission_title || "Mako"} · ${res.state.gamesense_gear || "Moderado"}`;
    }
  });
}

btnPause.addEventListener("click", () => {
  chrome.runtime.sendMessage({ type: "popup_toggle_pause" }, () => refresh());
});

btnSave.addEventListener("click", () => {
  chrome.runtime.sendMessage({ type: "popup_set_ws", ws_url: wsInput.value.trim() }, () => refresh());
});

refresh();
