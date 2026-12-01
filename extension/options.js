// SPDX-License-Identifier: AGPL-3.0-or-later
"use strict";

const fields = ["gatewayUrl", "token", "user", "consoleUrl"];
const checks = ["notify", "scanPaste"];
const $ = (id) => document.getElementById(id);

function show(text, kind) {
  $("result").textContent = text;
  $("result").className = kind || "";
}

let managedKeys = [];

async function load() {
  const settings = await dlpSettings();
  managedKeys = settings.managedKeys || [];
  for (const f of fields) $(f).value = settings[f] || "";
  for (const c of checks) $(c).checked = Boolean(settings[c]);
  // Réglages imposés par l'organisation : affichés, non modifiables.
  for (const key of managedKeys) {
    const input = $(key);
    if (!input) continue;
    input.disabled = true;
    input.title = "Réglage imposé par votre organisation";
  }
  if (managedKeys.length) {
    $("managed-note").hidden = false;
    if (managedKeys.includes("token")) $("token").value = "••••••••";
  }
}

async function save() {
  const current = await chrome.storage.local.get("settings");
  const settings = { ...(current.settings || {}) };
  for (const f of fields) if (!managedKeys.includes(f)) settings[f] = $(f).value.trim();
  for (const c of checks) if (!managedKeys.includes(c)) settings[c] = $(c).checked;
  if (!managedKeys.includes("gatewayUrl") && !dlpIsLocalUrl(settings.gatewayUrl)) {
    // Passerelle distante (démonstration, pilote) : HTTPS obligatoire, et approbation explicite
    // dans la fenêtre d'autorisation du navigateur, qui nomme le site.
    let url;
    try {
      url = new URL(settings.gatewayUrl);
    } catch (e) {
      show("Adresse de passerelle invalide.", "bad");
      return false;
    }
    if (url.protocol !== "https:") {
      show("Une passerelle distante doit être en HTTPS (seule une adresse locale peut rester en HTTP).", "bad");
      return false;
    }
    let granted = false;
    try {
      granted = await chrome.permissions.request({ origins: [url.origin + "/*"] });
    } catch (e) {
      granted = false;
    }
    if (!granted) {
      show("Autorisation refusée : vos messages ne seront pas envoyés à " + url.origin + ".", "bad");
      return false;
    }
    settings.remoteOrigin = url.origin;
  } else if (!managedKeys.includes("gatewayUrl")) {
    settings.remoteOrigin = "";
  }
  const consoleUrl = settings.consoleUrl;
  if (!managedKeys.includes("consoleUrl") && consoleUrl && !dlpIsLocalUrl(consoleUrl)
      && !(dlpOrigin(consoleUrl).startsWith("https://"))) {
    show("L'adresse de la console doit être locale ou en HTTPS.", "bad");
    return false;
  }
  await dlpSaveSettings(settings);
  return true;
}

$("form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (await save()) show("Réglages enregistrés.", "ok");
});

$("test").addEventListener("click", async () => {
  if (!(await save())) return;
  show("Test en cours…");
  const health = await chrome.runtime.sendMessage({ type: "health" });
  if (!health.ok) return show(health.reason === "bad_url"
    ? "Adresse de passerelle non autorisée : enregistrez les réglages pour l'approuver."
    : "Passerelle injoignable. Vérifiez qu'elle est démarrée, puis réessayez.", "bad");
  if (health.browser !== "enabled") return show("Passerelle joignable, mais DLP_EXTENSION_TOKEN n'est pas défini côté passerelle.", "bad");
  const reply = await chrome.runtime.sendMessage({
    type: "inspect", content: "Test de connexion : téléphone 699123456", site: "test-connexion", trigger: "test",
  });
  if (reply.error === "bad_token") return show("Jeton refusé par la passerelle : vérifiez sa valeur.", "bad");
  if (reply.error) return show("Échec du test (" + reply.error + ").", "bad");
  const labels = reply.result.findings.map((f) => f.label).join(", ") || "rien";
  const mode = reply.result.mode === "observe" ? "observation" : "masquage";
  const masked = reply.result.redacted_content ? " Texte envoyé : « " + reply.result.redacted_content + " »." : "";
  show("Connexion réussie (mode " + mode + ") : la passerelle a détecté « " + labels + " »." + masked, "ok");
  chrome.runtime.sendMessage({ type: "heartbeat" });
});

$("open-transparency").addEventListener("click", async (e) => {
  e.preventDefault();
  const settings = await dlpSettings();
  if (dlpGatewayAllowed(settings)) chrome.tabs.create({ url: dlpBase(settings.gatewayUrl) + "/transparence" });
});

load();
