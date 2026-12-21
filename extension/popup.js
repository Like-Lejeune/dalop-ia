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
  // -------------------------------------------------------- diagnostic de l'onglet actif
// Le rapport ne contient jamais le texte saisi : types de zone, libellés de l'interface du site,
// résultats des étapes du dernier envoi. Il peut être copié et envoyé à PsikaLab.
let lastReport = null;

function line(kind, text, detail) {
  const li = document.createElement("li");
  const ic = document.createElement("span");
  ic.className = "ic " + kind;
  ic.textContent = kind === "ok" ? "✓" : kind === "bad" ? "✗" : "!";
  const body = document.createElement("div");
  body.textContent = text;
  if (detail) {
    const d = document.createElement("div");
    d.className = "lib";
    d.textContent = detail;
    body.appendChild(d);
  }
  li.appendChild(ic);
  li.appendChild(body);
  $("diag").appendChild(li);
}

function renderDiagnostic(r, health) {
  const list = $("diag");
  while (list.firstChild) list.removeChild(list.firstChild);
  line(health.ok ? "ok" : "bad", health.ok ? "Passerelle joignable" : "Passerelle injoignable",
       health.ok ? "Mode : " + (health.mode === "observe" ? "observation" : "masquage") : "Les envois ne seront pas analysés.");
  line("ok", "Site surveillé : " + r.site, "Extension " + r.extension);
  line(r.profil.selecteurs_zone ? "ok" : "warn",
       r.profil.selecteurs_zone ? "Profil du site : " + (r.profil.source === "paquet" ? "paquet signé" : "intégré") : "Pas de profil pour ce site",
       r.profil.selecteurs_zone ? "version " + (r.profil.version || "?") : "Détection générique utilisée.");
  line(r.zone.trouvee ? "ok" : "bad", r.zone.trouvee ? "Zone de saisie trouvée" : "Zone de saisie introuvable",
       r.zone.trouvee ? r.zone.type + " (via " + r.zone.via + ")" : "Cliquez dans la zone de saisie puis relancez.");
  if (!r.bouton.trouve) line("warn", "Bouton d'envoi introuvable", "Normal si la zone est vide ; l'envoi par Entrée reste protégé.");
  else line(r.bouton.actif ? "ok" : "warn", "Bouton d'envoi : « " + r.bouton.libelle + " »",
            (r.bouton.actif ? "actif" : "inactif (zone vide ?)") + ", via " + r.bouton.via);
  const d = r.dernier_envoi;
  if (!d) {
    line("warn", "Aucun envoi intercepté sur cet onglet", "Envoyez un faux exemple puis relancez le diagnostic.");
    return;
  }
  line("ok", "Envoi intercepté il y a " + d.il_y_a_s + " s", d.declencheur + (d.zone ? " · " + d.zone : ""));
  line(d.analyse === "ok" ? "ok" : d.analyse === "en cours" ? "warn" : "bad", "Analyse : " + d.analyse,
       d.detections == null ? null : d.detections + " donnée(s) sensible(s) détectée(s)");
  if (d.remplacement) {
    line(d.remplacement === "ok" || d.remplacement === "rien à masquer" || d.remplacement.startsWith("non") ? "ok" : "bad",
         "Remplacement du texte : " + d.remplacement);
  }
  if (d.relance) line("ok", "Relance de l'envoi", d.relance);
  if (d.envoye === true) line("ok", "Envoi confirmé", "La zone de saisie a été vidée par le site.");
  else if (d.envoye === false) line("bad", "Envoi non confirmé", "Le texte est resté dans la zone : le site n'a peut-être pas accepté la relance.");
  else if (d.relance) line("warn", "Confirmation en attente", "Relancez le diagnostic dans quelques secondes.");
}

$("diag-run").addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const health = await chrome.runtime.sendMessage({ type: "health" });
  const list = $("diag");
  while (list.firstChild) list.removeChild(list.firstChild);
  $("diag-copy").hidden = true;
  let report = null;
  try {
    report = tab ? await chrome.tabs.sendMessage(tab.id, { type: "diagnose" }) : null;
  } catch (e) {
    report = null;
  }
  if (!report) {
    line("warn", "DaLoP IA n'est pas active sur cet onglet",
         "Site non surveillé, ou page ouverte avant l'installation de l'extension : rechargez-la.");
    return;
  }
  lastReport = { genere_le: new Date().toISOString(), passerelle: { joignable: Boolean(health.ok), mode: health.mode || null }, ...report };
  renderDiagnostic(report, health);
  $("diag-help").hidden = true;
  $("diag-copy").hidden = false;
});

$("diag-copy").addEventListener("click", async () => {
  if (!lastReport) return;
  await navigator.clipboard.writeText(JSON.stringify(lastReport, null, 2));
  $("diag-copy").textContent = "Copié ✓";
  setTimeout(() => { $("diag-copy").textContent = "Copier le rapport"; }, 1500);
});

render();
});

// -------------------------------------------------------- diagnostic de l'onglet actif
// Le rapport ne contient jamais le texte saisi : types de zone, libellés de l'interface du site,
// résultats des étapes du dernier envoi. Il peut être copié et envoyé à PsikaLab.
let lastReport = null;

function line(kind, text, detail) {
  const li = document.createElement("li");
  const ic = document.createElement("span");
  ic.className = "ic " + kind;
  ic.textContent = kind === "ok" ? "✓" : kind === "bad" ? "✗" : "!";
  const body = document.createElement("div");
  body.textContent = text;
  if (detail) {
    const d = document.createElement("div");
    d.className = "lib";
    d.textContent = detail;
    body.appendChild(d);
  }
  li.appendChild(ic);
  li.appendChild(body);
  $("diag").appendChild(li);
}

function renderDiagnostic(r, health) {
  const list = $("diag");
  while (list.firstChild) list.removeChild(list.firstChild);
  line(health.ok ? "ok" : "bad", health.ok ? "Passerelle joignable" : "Passerelle injoignable",
       health.ok ? "Mode : " + (health.mode === "observe" ? "observation" : "masquage") : "Les envois ne seront pas analysés.");
  line("ok", "Site surveillé : " + r.site, "Extension " + r.extension);
  line(r.profil.selecteurs_zone ? "ok" : "warn",
       r.profil.selecteurs_zone ? "Profil du site : " + (r.profil.source === "paquet" ? "paquet signé" : "intégré") : "Pas de profil pour ce site",
       r.profil.selecteurs_zone ? "version " + (r.profil.version || "?") : "Détection générique utilisée.");
  line(r.zone.trouvee ? "ok" : "bad", r.zone.trouvee ? "Zone de saisie trouvée" : "Zone de saisie introuvable",
       r.zone.trouvee ? r.zone.type + " (via " + r.zone.via + ")" : "Cliquez dans la zone de saisie puis relancez.");
  if (!r.bouton.trouve) line("warn", "Bouton d'envoi introuvable", "Normal si la zone est vide ; l'envoi par Entrée reste protégé.");
  else line(r.bouton.actif ? "ok" : "warn", "Bouton d'envoi : « " + r.bouton.libelle + " »",
            (r.bouton.actif ? "actif" : "inactif (zone vide ?)") + ", via " + r.bouton.via);
  const d = r.dernier_envoi;
  if (!d) {
    line("warn", "Aucun envoi intercepté sur cet onglet", "Envoyez un faux exemple puis relancez le diagnostic.");
    return;
  }
  line("ok", "Envoi intercepté il y a " + d.il_y_a_s + " s", d.declencheur + (d.zone ? " · " + d.zone : ""));
  line(d.analyse === "ok" ? "ok" : d.analyse === "en cours" ? "warn" : "bad", "Analyse : " + d.analyse,
       d.detections == null ? null : d.detections + " donnée(s) sensible(s) détectée(s)");
  if (d.remplacement) {
    line(d.remplacement === "ok" || d.remplacement === "rien à masquer" || d.remplacement.startsWith("non") ? "ok" : "bad",
         "Remplacement du texte : " + d.remplacement);
  }
  if (d.relance) line("ok", "Relance de l'envoi", d.relance);
  if (d.envoye === true) line("ok", "Envoi confirmé", "La zone de saisie a été vidée par le site.");
  else if (d.envoye === false) line("bad", "Envoi non confirmé", "Le texte est resté dans la zone : le site n'a peut-être pas accepté la relance.");
  else if (d.relance) line("warn", "Confirmation en attente", "Relancez le diagnostic dans quelques secondes.");
}

$("diag-run").addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const health = await chrome.runtime.sendMessage({ type: "health" });
  const list = $("diag");
  while (list.firstChild) list.removeChild(list.firstChild);
  $("diag-copy").hidden = true;
  let report = null;
  try {
    report = tab ? await chrome.tabs.sendMessage(tab.id, { type: "diagnose" }) : null;
  } catch (e) {
    report = null;
  }
  if (!report) {
    line("warn", "DaLoP IA n'est pas active sur cet onglet",
         "Site non surveillé, ou page ouverte avant l'installation de l'extension : rechargez-la.");
    return;
  }
  lastReport = { genere_le: new Date().toISOString(), passerelle: { joignable: Boolean(health.ok), mode: health.mode || null }, ...report };
  renderDiagnostic(report, health);
  $("diag-help").hidden = true;
  $("diag-copy").hidden = false;
});

$("diag-copy").addEventListener("click", async () => {
  if (!lastReport) return;
  await navigator.clipboard.writeText(JSON.stringify(lastReport, null, 2));
  $("diag-copy").textContent = "Copié ✓";
  setTimeout(() => { $("diag-copy").textContent = "Copier le rapport"; }, 1500);
});

render();
