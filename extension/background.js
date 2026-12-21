/* DaLoP IA — service worker : reçoit les textes captés par content.js et les fait analyser par la
 * passerelle locale. Le texte n'est jamais stocké : seules des statistiques (site, types détectés,
 * heure) sont gardées pour la fenêtre de l'extension.
 * SPDX-License-Identifier: AGPL-3.0-or-later */
"use strict";

importScripts("shared.js");

const MAX_RECENT = 20;

async function inspect(message) {
  const settings = await dlpSettings();
  const failMode = await currentFailMode(settings);
  if (!settings.token) return { error: "not_configured", failMode };
  if (!dlpGatewayAllowed(settings)) return { error: "bad_url", failMode };

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 4000);
  try {
    const response = await fetch(dlpBase(settings.gatewayUrl) + "/dlp/v1/browser/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-DLP-Extension-Token": settings.token },
      body: JSON.stringify({
        content: message.content.slice(0, 200000),
        site: message.site,
        trigger: message.trigger,
        user: settings.user || null,
        extension_version: chrome.runtime.getManifest().version,
      }),
      signal: controller.signal,
    });
    if (response.status === 401) return { error: "bad_token", failMode };
    if (!response.ok) return { error: "http_" + response.status, failMode };
    const result = await response.json();
    if (result.mode) modeCache = { mode: result.mode, at: Date.now() };
    if (message.trigger !== "test") await record(message.site, result);
    return { result, notify: settings.notify };
  } catch (e) {
    return { error: "unreachable", failMode };
  } finally {
    clearTimeout(timer);
  }
}

/* Comportement si la passerelle ne répond pas : imposé par l'organisation, sinon le dernier
 * annoncé par la passerelle (gardé pour être connu même quand elle est injoignable). */
async function currentFailMode(settings) {
  if (settings.failMode === "open" || settings.failMode === "closed") return settings.failMode;
  const { gateway } = await chrome.storage.local.get("gateway");
  return gateway && gateway.failMode === "closed" ? "closed" : "open";
}

async function rememberGateway(body) {
  if (!body) return;
  const gateway = { mode: body.browser_mode || body.mode, failMode: body.browser_fail_mode || body.fail_mode, at: Date.now() };
  await chrome.storage.local.set({ gateway });
}

// -------------------------------------------------------- signal de présence
// Toutes les 5 minutes, l'extension se signale à la passerelle avec un identifiant de poste
// tiré au hasard. La console repère ainsi les postes dont l'extension s'est tue (désactivée,
// supprimée). Aucun site visité ni contenu n'est transmis.
const HEARTBEAT_MINUTES = 5;

async function deviceId() {
  const { device } = await chrome.storage.local.get("device");
  if (device) return device;
  const id = crypto.randomUUID();
  await chrome.storage.local.set({ device: id });
  return id;
}

async function heartbeat() {
  const settings = await dlpSettings();
  if (!settings.token || !dlpGatewayAllowed(settings)) return { ok: false };
  try {
    const r = await fetch(dlpBase(settings.gatewayUrl) + "/dlp/v1/browser/heartbeat", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-DLP-Extension-Token": settings.token },
      body: JSON.stringify({
        device_id: await deviceId(),
        user: settings.user || null,
        extension_version: chrome.runtime.getManifest().version,
        managed: settings.managedKeys.length > 0,
      }),
    });
    if (r.ok) await rememberGateway(await r.json());
    return { ok: r.ok };
  } catch (e) {
    return { ok: false };
  }
}

// Le service worker redémarre souvent : ne recréer l'alarme que si elle n'existe pas.
chrome.alarms.get("dalop-heartbeat").then((alarm) => {
  if (!alarm) chrome.alarms.create("dalop-heartbeat", { periodInMinutes: HEARTBEAT_MINUTES, delayInMinutes: 0.1 });
});
chrome.alarms.onAlarm.addListener((alarm) => { if (alarm.name === "dalop-heartbeat") heartbeat(); });
chrome.runtime.onStartup.addListener(() => { heartbeat(); });
chrome.storage.onChanged.addListener((changes, area) => { if (area === "managed") heartbeat(); });

async function record(site, result) {
  const { stats } = await chrome.storage.local.get("stats");
  const today = new Date().toISOString().slice(0, 10);
  const s = stats && stats.day === today ? stats : { day: today, scanned: 0, flagged: 0, masked: 0, recent: [] };
  s.scanned += 1;
  if (result.findings.length) {
    s.flagged += 1;
    if (result.action === "redact") s.masked = (s.masked || 0) + 1;
    s.recent.unshift({ at: Date.now(), site, labels: result.findings.map((f) => f.label), severity: result.max_severity,
                       masked: result.action === "redact" });
    s.recent = s.recent.slice(0, MAX_RECENT);
  }
  await chrome.storage.local.set({ stats: s });
  await updateBadge(s.flagged);
}

async function updateBadge(count) {
  await chrome.action.setBadgeBackgroundColor({ color: "#f47230" });
  await chrome.action.setBadgeText({ text: count ? String(count > 99 ? "99+" : count) : "" });
}

// -------------------------------------------------------- profils des sites d'IA
// Sélecteurs de la zone de saisie et du bouton d'envoi, fournis par la passerelle (intégrés au
// moteur ou venus d'un paquet signé). Gardés une heure ; sans passerelle, le dernier connu sert,
// et à défaut la détection générique de content.js.
const SITES_TTL = 3600000;
async function siteProfiles(force) {
  const { sites } = await chrome.storage.local.get("sites");
  if (!force && sites && Date.now() - sites.at < SITES_TTL) return sites;
  const settings = await dlpSettings();
  if (!settings.token || !dlpGatewayAllowed(settings)) return sites || null;
  try {
    const r = await fetch(dlpBase(settings.gatewayUrl) + "/dlp/v1/browser/sites", {
      headers: { "X-DLP-Extension-Token": settings.token }, cache: "no-store",
    });
    if (!r.ok) return sites || null;
    const body = await r.json();
    const fresh = { at: Date.now(), version: String(body.version || ""), source: String(body.source || ""),
                    sites: body.sites && typeof body.sites === "object" ? body.sites : {} };
    await chrome.storage.local.set({ sites: fresh });
    return fresh;
  } catch (e) {
    return sites || null;
  }
}

async function siteProfile(host) {
  const all = await siteProfiles(false);
  const p = all && all.sites ? all.sites[host] : null;
  const list = (v) => (Array.isArray(v) ? v.filter((x) => typeof x === "string" && x.length <= 200).slice(0, 12) : []);
  return { profile: p ? { editeur: list(p.editeur), envoi: list(p.envoi) } : null,
           version: all ? all.version : null, source: all && p ? all.source : null };
}

// Mode de la passerelle (mask / observe), gardé une minute pour ne pas l'interroger à chaque page.
let modeCache = { mode: null, at: 0 };
async function currentMode() {
  if (modeCache.mode && Date.now() - modeCache.at < 60000) return modeCache.mode;
  const h = await health();
  return h.mode || "mask"; // passerelle muette : on reste prudent, l'envoi sera retenu puis relâché
}

async function health() {
  const settings = await dlpSettings();
  if (!dlpGatewayAllowed(settings)) return { ok: false, reason: "bad_url" };
  try {
    const r = await fetch(dlpBase(settings.gatewayUrl) + "/health", { cache: "no-store" });
    const body = await r.json();
    if (body.browser_mode) modeCache = { mode: body.browser_mode, at: Date.now() };
    await rememberGateway(body);
    return { ok: body.status === "ok", browser: body.browser, mode: body.browser_mode || null,
             configured: Boolean(settings.token) };
  } catch (e) {
    return { ok: false, reason: "unreachable" };
  }
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message && message.type === "inspect" && typeof message.content === "string") {
    inspect(message).then(sendResponse);
    return true; // réponse asynchrone
  }
  if (message && message.type === "mode") {
    currentMode().then((mode) => sendResponse({ mode }));
    return true;
  }
  if (message && message.type === "site-profile" && typeof message.host === "string") {
    siteProfile(message.host).then(sendResponse);
    return true;
  }
  if (message && message.type === "refresh-sites") {
    siteProfiles(true).then((s) => sendResponse({ ok: Boolean(s) }));
    return true;
  }
  if (message && message.type === "health") {
    health().then(sendResponse);
    return true;
  }
  if (message && message.type === "heartbeat") {
    heartbeat().then(sendResponse);
    return true;
  }
  if (message && message.type === "reset-stats") {
    chrome.storage.local.remove("stats").then(() => updateBadge(0)).then(() => sendResponse({ ok: true }));
    return true;
  }
  return false;
});

chrome.runtime.onInstalled.addListener(async (details) => {
  if (details.reason !== "install") return;
  const settings = await dlpSettings();
  if (!settings.token) chrome.runtime.openOptionsPage();
  // L'employé voit d'abord ce que l'extension contrôle et ce qu'elle ne garde pas.
  const h = await health();
  if (h.ok) chrome.tabs.create({ url: dlpBase(settings.gatewayUrl) + "/transparence" });
  heartbeat();
});


// ------------------------------------------- page d'essai d'une passerelle distante
// La page /dlp-test/ d'une passerelle distante approuvée (instance de démonstration) reçoit le
// même script que les sites d'IA, pour essayer l'extension sans toucher à un vrai service.
async function syncRemoteTestPage() {
  try {
    const old = await chrome.scripting.getRegisteredContentScripts({ ids: ["dalop-remote-test"] });
    if (old.length) await chrome.scripting.unregisterContentScripts({ ids: ["dalop-remote-test"] });
    const settings = await dlpSettings();
    if (dlpIsLocalUrl(settings.gatewayUrl) || !dlpGatewayAllowed(settings)) return;
    const origin = dlpOrigin(settings.gatewayUrl);
    if (!(await chrome.permissions.contains({ origins: [origin + "/*"] }))) return;
    await chrome.scripting.registerContentScripts([{
      id: "dalop-remote-test", matches: [origin + "/dlp-test/*"], js: ["content.js"], runAt: "document_idle",
    }]);
  } catch (e) {
    // pas bloquant : seule la page d'essai distante est concernée
  }
}
syncRemoteTestPage();
chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "managed" || (area === "local" && changes.settings)) syncRemoteTestPage();
});
