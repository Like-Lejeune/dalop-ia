/* DaLoP IA — script injecté dans les sites d'IA (chatgpt.com, claude.ai...).
 * SPDX-License-Identifier: AGPL-3.0-or-later
 *
 * Mode « masquer » (par défaut) : quand l'utilisateur envoie un message (Entrée ou bouton
 * d'envoi), l'envoi est retenu le temps que la passerelle locale l'analyse (quelques dizaines de
 * millisecondes). Si elle trouve des données sensibles, le texte de la zone de saisie est remplacé
 * par sa version masquée ([TELEPHONE_1], [RIB_1]...) puis l'envoi est relancé. L'assistant d'IA ne
 * reçoit jamais les valeurs d'origine.
 *
 * Mode « observer » : l'envoi n'est jamais retenu ; l'analyse se fait en parallèle et une
 * notification signale les données détectées.
 *
 * Si la passerelle ne répond pas : par défaut (essai) le message part tel quel et l'utilisateur
 * est prévenu ; en mode « fermé » (DLP_BROWSER_FAIL_MODE=closed ou stratégie de groupe),
 * l'envoi est bloqué.
 *
 * Zones de saisie et boutons d'envoi : d'abord les sélecteurs du profil du site (fournis par la
 * passerelle, mis à jour par paquet signé quand un site change sa page), puis une détection
 * générique si le profil ne trouve rien.
 *
 * Diagnostic : la fenêtre de l'extension peut demander l'état de la page (zone de saisie et
 * bouton trouvés, étapes du dernier envoi). Le diagnostic ne contient jamais le texte saisi,
 * seulement des types, des libellés de l'interface du site et des résultats d'étapes.
 */
(function () {
  "use strict";
  if (window.__dalopLoaded) return;
  window.__dalopLoaded = true;

  const SITE = location.hostname;
  const SEND_LABEL = /(send|envoy|submit|soumettre|ask|demander|poser)/i;
  const MIN_LENGTH = 3;
  let mode = "mask";         // mis à jour depuis la passerelle (via le service worker)
  let lastEditor = null;
  let lastText = "";
  let lastAt = 0;
  let pending = false;       // un envoi est en cours d'analyse
  let bypass = false;        // l'événement suivant est notre propre relance : le laisser passer
  let warnedAt = 0;
  let profile = { editeur: [], envoi: [] };
  let profileInfo = { source: null, version: null };
  const diag = { interceptions: 0, last: null };

  // ------------------------------------------------------------------ profil du site
  function loadProfile() {
    let reply;
    try {
      reply = chrome.runtime.sendMessage({ type: "site-profile", host: SITE });
    } catch (e) {
      return;
    }
    reply.then((r) => {
      if (!r) return;
      if (r.profile) profile = r.profile;
      profileInfo = { source: r.source, version: r.version };
    }).catch(() => {});
  }
  loadProfile();
  setInterval(loadProfile, 600000);

  function matchesAny(el, selectors) {
    for (const sel of selectors) {
      try {
        if (el.matches(sel)) return true;
      } catch (e) { /* sélecteur invalide : ignoré */ }
    }
    return false;
  }

  function queryAll(selectors) {
    const found = [];
    for (const sel of selectors) {
      try {
        for (const el of document.querySelectorAll(sel)) if (!found.includes(el)) found.push(el);
      } catch (e) { /* sélecteur invalide : ignoré */ }
    }
    return found;
  }

  function visible(el) {
    return Boolean(el && el.isConnected && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
  }

  /* Description d'un élément pour le diagnostic : sa nature, jamais son contenu. */
  function describe(el) {
    if (!el) return null;
    let kind = el.tagName === "TEXTAREA" ? "zone de texte" : el.tagName === "INPUT" ? "champ texte"
      : el.isContentEditable ? "éditeur riche" : el.tagName.toLowerCase();
    const cls = typeof el.className === "string" ? el.className : "";
    if (/ProseMirror/.test(cls)) kind += " (ProseMirror)";
    else if (/ql-editor/.test(cls)) kind += " (Quill)";
    else if (/lexical|editor/i.test(cls)) kind += " (éditeur)";
    return kind + (el.id ? " #" + el.id.slice(0, 40) : "");
  }

  function buttonLabel(b) {
    if (!b) return null;
    const label = b.getAttribute("aria-label") || b.getAttribute("data-testid") || b.getAttribute("title")
      || (b.textContent || "").trim() || b.id || b.tagName.toLowerCase();
    return label.slice(0, 60);
  }

  // ------------------------------------------------------------------ mode
  function refreshMode() {
    let reply;
    try {
      reply = chrome.runtime.sendMessage({ type: "mode" });
    } catch (e) {
      return;
    }
    reply.then((r) => { if (r && (r.mode === "mask" || r.mode === "observe")) mode = r.mode; }).catch(() => {});
  }
  refreshMode();
  setInterval(refreshMode, 60000);

  // ------------------------------------------------------------------ zones de saisie
  function isEditor(node) {
    if (!node || node.nodeType !== 1) return false;
    if (node.tagName === "TEXTAREA") return true;
    if (node.tagName === "INPUT" && /^(text|search)$/i.test(node.type || "text")) return true;
    return node.isContentEditable === true || (profile.editeur.length > 0 && matchesAny(node, profile.editeur));
  }

  function editorRoot(node) {
    // Dans un éditeur riche, la cible peut être un paragraphe interne : remonter à la racine éditable.
    let current = node;
    while (current && current.parentElement && current.parentElement.isContentEditable) current = current.parentElement;
    return current;
  }

  function readText(editor) {
    if (!editor) return "";
    if (editor.tagName === "TEXTAREA" || editor.tagName === "INPUT") return editor.value || "";
    return editor.innerText || editor.textContent || "";
  }

  /* Cherche, en remontant depuis `start`, l'élément le plus proche qui correspond : sur une page
   * avec plusieurs zones de saisie, on prend toujours celle qui va avec le bouton (et inversement). */
  function nearest(start, selector, accept) {
    let scope = start.parentElement;
    for (let depth = 0; scope && depth < 8; depth += 1, scope = scope.parentElement) {
      for (const el of scope.querySelectorAll(selector)) if (el !== start && accept(el)) return el;
    }
    return null;
  }

  function profileEditor(nonEmpty) {
    return queryAll(profile.editeur).map(editorRoot).find((e) => visible(e) && (!nonEmpty || readText(e).trim() !== "")) || null;
  }

  function findEditorNear(button) {
    return profileEditor(true)
      || nearest(button, "textarea, [contenteditable='true'], [contenteditable=''], input[type='text']",
                 (c) => readText(c).trim() !== "") || lastEditor;
  }

  function usable(b) {
    return !b.disabled && b.getAttribute("aria-disabled") !== "true";
  }

  function sendButtonNear(editor, includeDisabled) {
    const accept = (b) => visible(b) && (includeDisabled || usable(b));
    return queryAll(profile.envoi).find(accept)
      || nearest(editor, "button, [role='button']", (b) => isSendButton(b) && (includeDisabled || usable(b)));
  }

  function isSendButton(button) {
    if (profile.envoi.length && matchesAny(button, profile.envoi)) return true;
    const label = [button.getAttribute("aria-label"), button.getAttribute("data-testid"), button.getAttribute("title"),
                   button.type === "submit" ? "submit" : "", button.textContent].join(" ");
    return SEND_LABEL.test(label);
  }

  /* Remplace le contenu de la zone de saisie de façon que le site (React, ProseMirror...) le voie. */
  function replaceText(editor, text) {
    editor.focus();
    if (editor.tagName === "TEXTAREA" || editor.tagName === "INPUT") {
      const proto = editor.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, "value").set.call(editor, text);
      editor.dispatchEvent(new Event("input", { bubbles: true }));
      return readText(editor) === text;
    }
    const range = document.createRange();
    range.selectNodeContents(editor);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    let done = false;
    try {
      done = document.execCommand("insertText", false, text);
    } catch (e) {
      done = false;
    }
    if (!done) {
      editor.textContent = text;
      editor.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertReplacementText", data: text }));
    }
    return readText(editor).trim() === text.trim();
  }

  /* Relance l'envoi : bouton d'envoi s'il existe, sinon touche Entrée simulée. */
  function resend(editor, button) {
    setTimeout(() => {
      bypass = true;
      try {
        const target = button && button.isConnected && !button.disabled ? button : sendButtonNear(editor);
        if (diag.last) diag.last.relance = target ? "bouton « " + buttonLabel(target) + " »" : "touche Entrée simulée";
        if (target) {
          target.click();
        } else {
          const init = { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true };
          editor.dispatchEvent(new KeyboardEvent("keydown", init));
          editor.dispatchEvent(new KeyboardEvent("keypress", init));
          editor.dispatchEvent(new KeyboardEvent("keyup", init));
        }
      } finally {
        bypass = false;
        pending = false;
      }
      confirmSent(editor);
    }, 60); // laisse le temps au site de prendre en compte le nouveau texte
  }

  /* Le site a-t-il vraiment envoyé ? Après un envoi, les assistants vident la zone de saisie. */
  function confirmSent(editor) {
    const attempt = diag.last;
    if (!attempt) return;
    attempt.envoye = null;
    setTimeout(() => {
      const current = editor && editor.isConnected ? editor : (profileEditor(false) || lastEditor);
      attempt.envoye = current ? readText(current).trim() === "" : null;
    }, 2500);
  }

  function startAttempt(trigger, editor) {
    diag.interceptions += 1;
    diag.last = { a: Date.now(), declencheur: trigger, zone: describe(editor), analyse: "en cours",
                  detections: null, remplacement: null, relance: null, envoye: null };
    return diag.last;
  }

  // ------------------------------------------------------------------ analyse
  function ask(content, trigger) {
    try {
      return chrome.runtime.sendMessage({ type: "inspect", content, site: SITE, trigger });
    } catch (e) {
      return Promise.resolve({ error: "stale" }); // extension rechargée : ce script est périmé
    }
  }

  /* Mode observer : analyse en parallèle, l'envoi n'est pas touché. */
  function observe(text, trigger) {
    const content = (text || "").trim();
    if (content.length < MIN_LENGTH) return;
    const now = Date.now();
    if (content === lastText && now - lastAt < 2000) return; // même envoi capté deux fois
    lastText = content;
    lastAt = now;
    const attempt = trigger === "paste" ? null : startAttempt("observation", lastEditor);
    ask(content, trigger).then((reply) => {
      if (reply && reply.result && reply.result.mode) mode = reply.result.mode;
      if (reply && reply.error) {
        if (attempt) attempt.analyse = "erreur : " + reply.error;
        return warn(reply.error, false);
      }
      const result = reply && reply.result;
      if (attempt && result) {
        attempt.analyse = "ok";
        attempt.detections = result.findings.length;
        attempt.remplacement = "non (mode observation)";
      }
      if (result && result.findings.length && reply.notify) {
        toast("Données sensibles détectées dans votre message", result.findings.map((f) => f.label), result.max_severity,
              "Mode observation : le message a été envoyé tel quel.");
      }
    }).catch(() => {});
  }

  /* Mode masquer : retient l'envoi, masque si besoin, puis relance. */
  function protect(event, editor, button) {
    const content = readText(editor).trim();
    if (content.length < MIN_LENGTH) return; // rien à analyser : l'envoi suit son cours
    event.preventDefault();
    event.stopImmediatePropagation();
    pending = true;
    const attempt = startAttempt(event.type === "keydown" ? "touche Entrée" : "clic sur « " + buttonLabel(button) + " »", editor);
    ask(content, "submit").then((reply) => {
      if (reply && reply.result && reply.result.mode) mode = reply.result.mode;
      if (!reply || reply.error) {
        attempt.analyse = "erreur : " + (reply ? reply.error : "sans réponse");
        if (reply && reply.failMode === "closed" && reply.error !== "stale") {
          pending = false;
          return toast("Envoi bloqué : la protection DaLoP IA ne répond pas", [], "critical",
                       "Votre organisation n'autorise pas l'envoi sans analyse. Réessayez dans un instant ou contactez le service informatique.");
        }
        warn(reply ? reply.error : "unreachable", true);
        return resend(editor, button);
      }
      const result = reply.result;
      attempt.analyse = "ok";
      attempt.detections = result.findings.length;
      attempt.remplacement = result.action === "redact" ? "en cours" : "rien à masquer";
      if (result.action === "redact" && typeof result.redacted_content === "string") {
        const replaced = replaceText(editor, result.redacted_content);
        attempt.remplacement = replaced ? "ok" : "échec (le site a refusé le nouveau texte)";
        if (!replaced) {
          // Le site n'a pas accepté le remplacement : ne rien envoyer plutôt qu'envoyer l'original.
          pending = false;
          toast("Masquage impossible sur ce site", result.findings.map((f) => f.label), "critical",
                "Le message n'a pas été envoyé. Retirez les données sensibles puis renvoyez-le.");
          return;
        }
        if (reply.notify) {
          toast("Données masquées avant l'envoi", result.findings.map((f) => f.label), result.max_severity,
                "L'assistant reçoit des jetons comme [TELEPHONE_1] à la place des valeurs.");
        }
      } else if (result.findings.length && reply.notify) {
        toast("Données sensibles détectées dans votre message", result.findings.map((f) => f.label), result.max_severity,
              "Mode observation : le message a été envoyé tel quel.");
      }
      resend(editor, button);
    }).catch(() => {
      attempt.analyse = "erreur : passerelle injoignable";
      warn("unreachable", true);
      resend(editor, button);
    });
  }

  function warn(error, sentUnprotected) {
    if (error === "stale") return;
    const now = Date.now();
    if (!sentUnprotected && now - warnedAt < 60000) return;
    warnedAt = now;
    const tail = sentUnprotected ? " Le message est parti sans protection." : "";
    if (error === "not_configured" || error === "bad_token") {
      toast("DaLoP IA n'est pas configurée : renseignez le jeton dans ses réglages." + tail, [], "info");
    } else {
      toast("Passerelle DaLoP IA injoignable : vérifiez qu'elle est démarrée." + tail, [], "info");
    }
  }

  // ------------------------------------------------------------------ écoute (phase de capture)
  document.addEventListener("focusin", (e) => {
    const target = editorRoot(e.target);
    if (isEditor(target)) lastEditor = target;
  }, true);

  // Entrée (sans Maj) dans une zone de saisie = envoi sur la plupart des assistants.
  document.addEventListener("keydown", (e) => {
    if (bypass || e.key !== "Enter" || e.shiftKey || e.isComposing || e.altKey) return;
    const target = editorRoot(e.target);
    if (!isEditor(target)) return;
    lastEditor = target;
    if (pending) { e.preventDefault(); e.stopImmediatePropagation(); return; } // pas de double envoi
    if (mode === "mask") protect(e, target, null);
    else observe(readText(target), "submit");
  }, true);

  // Clic sur un bouton d'envoi.
  document.addEventListener("click", (e) => {
    if (bypass) return;
    const button = e.target && e.target.closest && e.target.closest("button, [role='button']");
    if (!button || !isSendButton(button)) return;
    const editor = findEditorNear(button);
    if (!editor) return;
    if (pending) { e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (mode === "mask") protect(e, editor, button);
    else observe(readText(editor), "submit");
  }, true);

  // Formulaire soumis autrement (ex. Ctrl+Entrée) : signalement seulement.
  document.addEventListener("submit", (e) => {
    if (bypass || pending) return;
    const editor = e.target.querySelector && e.target.querySelector("textarea, [contenteditable='true']");
    if (editor && mode !== "mask") observe(readText(editor), "submit");
  }, true);

  // Collage (désactivé par défaut, activable dans les réglages) : signalement seulement.
  document.addEventListener("paste", async (e) => {
    if (!isEditor(editorRoot(e.target))) return;
    const { settings } = await chrome.storage.local.get("settings");
    if (!settings || !settings.scanPaste) return;
    const text = e.clipboardData && e.clipboardData.getData("text/plain");
    if (text && text.trim().length >= MIN_LENGTH) observe(text, "paste");
  }, true);

  // ------------------------------------------------------------------ diagnostic
  function snapshot() {
    const fromProfile = profileEditor(false);
    const editor = fromProfile || (lastEditor && lastEditor.isConnected ? lastEditor : null)
      || [...document.querySelectorAll("textarea, [contenteditable='true'], input[type='text']")].map(editorRoot).find(visible) || null;
    const button = editor ? sendButtonNear(editor, true) : queryAll(profile.envoi).find(visible) || null;
    return {
      site: SITE,
      extension: chrome.runtime.getManifest().version,
      mode,
      profil: { source: profileInfo.source || "générique", version: profileInfo.version,
                selecteurs_zone: profile.editeur.length, selecteurs_envoi: profile.envoi.length },
      zone: editor ? { trouvee: true, via: fromProfile ? "profil" : "générique", type: describe(editor) } : { trouvee: false },
      bouton: button ? { trouve: true, libelle: buttonLabel(button), actif: usable(button),
                         via: profile.envoi.length && matchesAny(button, profile.envoi) ? "profil" : "générique" }
                     : { trouve: false },
      interceptions: diag.interceptions,
      dernier_envoi: diag.last ? { ...diag.last, il_y_a_s: Math.round((Date.now() - diag.last.a) / 1000), a: undefined } : null,
    };
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message && message.type === "diagnose") {
      loadProfile();
      sendResponse(snapshot());
    }
    return false;
  });

  // ------------------------------------------------------------------ notification
  let host = null;
  let hideTimer = null;
  function toast(title, labels, severity, note) {
    if (!host) {
      host = document.createElement("div");
      host.setAttribute("data-dalop-toast", "");
      host.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:2147483647;";
      host.attachShadow({ mode: "open" });
      document.documentElement.appendChild(host);
    }
    const root = host.shadowRoot;
    while (root.firstChild) root.removeChild(root.firstChild);
    const style = document.createElement("style");
    style.textContent = `
      .box { font: 13px/1.4 system-ui, -apple-system, "Segoe UI", sans-serif; background: #fff; color: #191919;
             border: 1px solid rgba(11,11,11,.12); border-left: 4px solid var(--accent); border-radius: 10px;
             box-shadow: 0 6px 24px rgba(0,0,0,.18); padding: 10px 30px 10px 12px; max-width: 360px; position: relative; }
      .title { font-weight: 600; margin: 0 0 4px; display: flex; gap: 6px; align-items: center; }
      .icon { width: 16px; height: 16px; border-radius: 50%; background: var(--accent); color: #fff; font-size: 11px;
              display: inline-flex; align-items: center; justify-content: center; flex: none; }
      .labels { margin: 0 0 4px; }
      .note { color: #666; font-size: 12px; margin: 0; }
      .brand { color: #888; font-size: 11px; margin: 6px 0 0; }
      button { position: absolute; top: 4px; right: 6px; border: 0; background: none; font-size: 16px; color: #666; cursor: pointer; }
      @media (prefers-color-scheme: dark) {
        .box { background: #191919; color: #efefef; border-color: rgba(255,255,255,.12); }
        .note, .brand, button { color: #9c9c9c; }
      }`;
    root.appendChild(style);
    const accent = severity === "critical" ? "#dc3c3d" : severity === "high" ? "#f18a59" : severity === "info" ? "#257de0" : "#fbb315";
    const box = document.createElement("div");
    box.className = "box";
    box.style.setProperty("--accent", accent);
    box.setAttribute("role", "status");
    const t = document.createElement("p");
    t.className = "title";
    const icon = document.createElement("span");
    icon.className = "icon";
    icon.textContent = severity === "info" ? "i" : "!";
    t.appendChild(icon);
    t.appendChild(document.createTextNode(title));
    box.appendChild(t);
    if (labels.length) {
      const l = document.createElement("p");
      l.className = "labels";
      l.textContent = labels.join(" · ");
      box.appendChild(l);
    }
    if (note) {
      const n = document.createElement("p");
      n.className = "note";
      n.textContent = note;
      box.appendChild(n);
    }
    const brand = document.createElement("p");
    brand.className = "brand";
    brand.textContent = "DaLoP IA";
    box.appendChild(brand);
    const close = document.createElement("button");
    close.setAttribute("aria-label", "Fermer");
    close.textContent = "×";
    close.addEventListener("click", () => { host.style.display = "none"; });
    box.appendChild(close);
    root.appendChild(box);
    host.style.display = "block";
    clearTimeout(hideTimer);
    hideTimer = setTimeout(() => { host.style.display = "none"; }, 8000);
  }
})();
