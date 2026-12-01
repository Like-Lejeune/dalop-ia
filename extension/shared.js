// SPDX-License-Identifier: AGPL-3.0-or-later
/* Réglages et statistiques partagés par le service worker, la fenêtre et les options.
 *
 * Deux sources de réglages :
 *  - ceux de l'employé (page de réglages), dans chrome.storage.local ;
 *  - ceux imposés par l'organisation (stratégie de groupe / Intune), dans chrome.storage.managed.
 * Les réglages imposés l'emportent et ne sont pas modifiables dans la page de réglages. */
"use strict";

const DLP_DEFAULTS = {
  gatewayUrl: "http://127.0.0.1:8090",
  consoleUrl: "http://127.0.0.1:8070",
  token: "",
  user: "",
  notify: true,
  scanPaste: false,
  failMode: "",          // vide = celui annoncé par la passerelle (DLP_BROWSER_FAIL_MODE)
};
const DLP_MANAGEABLE = ["gatewayUrl", "token", "consoleUrl", "failMode", "notify"];

async function dlpManaged() {
  try {
    const managed = await chrome.storage.managed.get(DLP_MANAGEABLE);
    return managed || {};
  } catch (e) {
    return {}; // pas de stratégie (installation manuelle)
  }
}

async function dlpSettings() {
  const stored = await chrome.storage.local.get("settings");
  const managed = await dlpManaged();
  const settings = { ...DLP_DEFAULTS, ...(stored.settings || {}), ...managed };
  settings.managedKeys = Object.keys(managed);
  return settings;
}

async function dlpSaveSettings(settings) {
  const clean = { ...DLP_DEFAULTS, ...settings };
  delete clean.managedKeys;
  await chrome.storage.local.set({ settings: clean });
}

function dlpIsLocalUrl(value) {
  try {
    const u = new URL(value);
    return (u.protocol === "http:" || u.protocol === "https:") && (u.hostname === "127.0.0.1" || u.hostname === "localhost");
  } catch (e) {
    return false;
  }
}

function dlpOrigin(url) {
  try {
    return new URL(url).origin;
  } catch (e) {
    return "";
  }
}

/* Adresse autorisée :
 *  - locale (127.0.0.1, localhost) ;
 *  - ou en HTTPS et imposée par l'organisation (stratégie de groupe) ;
 *  - ou en HTTPS et approuvée par l'utilisateur dans la fenêtre d'autorisation du navigateur
 *    (instance de démonstration, passerelle d'un pilote). Dans une organisation, la stratégie
 *    impose l'adresse : un employé ne peut pas la changer. */
function dlpGatewayAllowed(settings) {
  if (dlpIsLocalUrl(settings.gatewayUrl)) return true;
  let url;
  try {
    url = new URL(settings.gatewayUrl);
  } catch (e) {
    return false;
  }
  if (url.protocol !== "https:") return false;
  if ((settings.managedKeys || []).includes("gatewayUrl")) return true;
  return Boolean(settings.remoteOrigin) && settings.remoteOrigin === url.origin;
}

function dlpBase(url) {
  return String(url || "").replace(/\/+$/, "");
}
