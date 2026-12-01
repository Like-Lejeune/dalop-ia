// SPDX-License-Identifier: AGPL-3.0-or-later
"use strict";

const $ = (id) => document.getElementById(id);

function setStatus(kind, text) {
  $("status").className = "status " + kind;
  $("status-text").textContent = text;
}

async function render() {
  const settings = await dlpSettings();
  const health = await chrome.runtime.sendMessage({ type: "health" });
  if (!settings.token) setStatus("warn", "Non configurée : renseignez le jeton dans les réglages.");
  else if (!health.ok) setStatus("bad", "Passerelle injoignable (" + settings.gatewayUrl + ")");
  else if (health.browser !== "enabled") setStatus("warn", "Passerelle sans jeton d'extension (DLP_EXTENSION_TOKEN).");
  else setStatus("ok", "Connectée à la passerelle locale");
  const mode = health.mode || (health.ok ? "mask" : null);
  $("mode").textContent = mode === "observe" ? "Observation" : mode === "mask" ? "Masquage" : "Hors ligne";
  $("mode").title = mode === "observe" ? "Signale les données sensibles, n'intervient pas"
    : mode === "mask" ? "Remplace les données sensibles par des jetons avant l'envoi" : "";

  const { stats } = await chrome.storage.local.get("stats");
  const today = new Date().toISOString().slice(0, 10);
  const s = stats && stats.day === today ? stats : { scanned: 0, flagged: 0, masked: 0, recent: [] };
  $("scanned").textContent = s.scanned;
  $("flagged").textContent = s.flagged;
  $("masked").textContent = s.masked || 0;
  const list = $("recent");
  while (list.firstChild) list.removeChild(list.firstChild);
  for (const item of s.recent.slice(0, 6)) {
    const li = document.createElement("li");
    const sev = document.createElement("span");
    sev.className = "sev " + (item.severity || "medium");
    li.appendChild(sev);
    const body = document.createElement("div");
    const top = document.createElement("div");
    top.className = "site";
    top.textContent = item.site + " · " + new Date(item.at).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    const labels = document.createElement("div");
    labels.textContent = item.labels.join(", ") + (item.masked ? " — masqué" : "");
    body.appendChild(top);
    body.appendChild(labels);
    li.appendChild(body);
    list.appendChild(li);
  }
  $("empty").hidden = s.recent.length > 0;
}

$("open-options").addEventListener("click", (e) => { e.preventDefault(); chrome.runtime.openOptionsPage(); });
$("open-transparency").addEventListener("click", async (e) => {
  e.preventDefault();
  const settings = await dlpSettings();
  if (dlpGatewayAllowed(settings)) chrome.tabs.create({ url: dlpBase(settings.gatewayUrl) + "/transparence" });
});
$("open-console").addEventListener("click", async (e) => {
  e.preventDefault();
  const settings = await dlpSettings();
  if (dlpIsLocalUrl(settings.consoleUrl) || dlpOrigin(settings.consoleUrl).startsWith("https://")) chrome.tabs.create({ url: settings.consoleUrl });
});
$("reset").addEventListener("click", async (e) => {
  e.preventDefault();
  await chrome.runtime.sendMessage({ type: "reset-stats" });
  render();
});

render();
