/* Console DaLoP IA (SPDX-License-Identifier: AGPL-3.0-or-later) — tableau de bord. Aucune bibliothèque externe : fonctionne hors ligne.
 * Toutes les chaînes venant des données sont insérées avec textContent (jamais innerHTML). */
(function () {
  "use strict";

  const ACTION_ORDER = ["allow", "monitor", "redact", "block"]; // ordre d'empilement validé
  const ACTION_LABEL = { allow: "Autorisée", monitor: "Surveillée", redact: "Masquée", block: "Bloquée",
                         fail_open: "Laissée passer (moteur en panne)" };
  const SVG_NS = "http://www.w3.org/2000/svg";
  const nf = new Intl.NumberFormat("fr-FR");
  const pf = new Intl.NumberFormat("fr-FR", { style: "percent", maximumFractionDigits: 1 });
  const tz = -new Date().getTimezoneOffset();

  const params = new URLSearchParams(location.search);
  const state = {
    period: params.get("period") || "7d",
    app: params.get("app") || "",
    provider: params.get("provider") || "",
    action: params.get("action") || "",
  };
  let lastSummary = null;
  let lastEvents = null;
  let lastDiscovery = null;
  let lastDevices = null;
  let timer = null;

  const $ = (id) => document.getElementById(id);
  const css = (name) => getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(name).trim();
  const actionColor = (a) => css("--c-" + a) || css("--axis");

  // ------------------------------------------------------------ utilitaires DOM
  function el(tag, attrs, text) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function svg(tag, attrs, text) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function swatch(color, cls) {
    const s = el("span", { class: cls || "swatch" });
    s.style.background = color;
    return s;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  function table(container, columns, rows) {
    clear(container);
    if (!rows.length) { container.appendChild(el("p", { class: "empty" }, "Aucune donnée sur la période.")); return; }
    const t = el("table");
    const head = el("tr");
    for (const c of columns) head.appendChild(el("th", c.num ? { class: "num" } : {}, c.label));
    t.appendChild(el("thead")).appendChild(head);
    const body = el("tbody");
    for (const row of rows) {
      const tr = el("tr");
      for (const c of columns) {
        const td = el("td", { class: [c.num ? "num" : "", c.mono ? "mono" : ""].join(" ").trim() });
        const value = c.value(row);
        if (value instanceof Node) td.appendChild(value); else td.textContent = value;
        tr.appendChild(td);
      }
      body.appendChild(tr);
    }
    t.appendChild(body);
    container.appendChild(t);
  }

  function actionTag(action) {
    const span = el("span", { class: "tag" });
    span.appendChild(swatch(actionColor(action)));
    span.appendChild(document.createTextNode(ACTION_LABEL[action] || action));
    return span;
  }

  // ---------------------------------------------------------------- infobulle
  const tip = $("tooltip");
  function showTip(evt, title, rows) {
    clear(tip);
    tip.appendChild(el("div", { class: "t-title" }, title));
    for (const r of rows) {
      const row = el("div", { class: "t-row" });
      const k = el("span", { class: "k" });
      if (r.color) { const key = el("span", { class: "line-key" }); key.style.background = r.color; k.appendChild(key); }
      k.appendChild(document.createTextNode(r.label));
      row.appendChild(k);
      row.appendChild(el("span", { class: "v" }, r.value));
      tip.appendChild(row);
    }
    tip.hidden = false;
    let x, y;
    if (evt.type === "focus") {
      const box = evt.target.getBoundingClientRect();
      x = box.left + box.width / 2; y = box.top;
    } else { x = evt.clientX; y = evt.clientY; }
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.min(window.innerWidth - w - 8, Math.max(8, x + 14)) + "px";
    tip.style.top = Math.max(8, y - h - 12) + "px";
  }
  function hideTip() { tip.hidden = true; }
  function hover(node, titleFn, rowsFn) {
    node.setAttribute("tabindex", "0");
    const show = (e) => showTip(e, titleFn(), rowsFn());
    node.addEventListener("pointermove", show);
    node.addEventListener("focus", show);
    node.addEventListener("pointerleave", hideTip);
    node.addEventListener("blur", hideTip);
  }

  // ------------------------------------------------------------------ échelles
  function niceMax(v) {
    if (v <= 0) return 4;
    const pow = Math.pow(10, Math.floor(Math.log10(v)));
    for (const m of [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * pow >= v) return m * pow;
    return 10 * pow;
  }
  function compact(v) {
    if (v >= 10000) return nf.format(Math.round(v / 1000)) + " k";
    return nf.format(v);
  }
  // Rectangle à extrémité arrondie (4 px) côté donnée, carré côté base.
  function roundedEnd(x, y, w, h, side, r) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    if (side === "top") {
      return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
    }
    return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
  }

  function parseLocal(s) { // "2026-11-26T09:00" déjà en heure locale
    const [d, t] = s.split("T");
    const [y, m, day] = d.split("-").map(Number);
    const [hh, mm] = (t || "00:00").split(":").map(Number);
    return new Date(y, m - 1, day, hh, mm);
  }
  function bucketLabel(s, hourly, long) {
    const d = parseLocal(s);
    if (hourly) {
      const h = d.getHours() + " h";
      return long ? d.toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short" }) + ", " + h : h;
    }
    return d.toLocaleDateString("fr-FR", long ? { weekday: "long", day: "numeric", month: "long" }
                                               : { weekday: "short", day: "numeric" });
  }

  // ------------------------------------------------- colonnes empilées (activité)
  function renderActivity(data) {
    const box = $("activity-chart");
    clear(box);
    const points = data.timeline.points;
    const series = ACTION_ORDER.filter((a) => data.timeline.series.includes(a))
      .concat(data.timeline.series.filter((a) => !ACTION_ORDER.includes(a)));
    const hourly = data.window.granularity === "hour";
    $("activity-sub").textContent = hourly ? "Requêtes par heure" : "Requêtes par jour";

    const legend = $("activity-legend");
    clear(legend);
    for (const a of series) {
      const li = el("li"); li.appendChild(swatch(actionColor(a))); li.appendChild(document.createTextNode(ACTION_LABEL[a] || a));
      legend.appendChild(li);
    }
    const totals = points.map((p) => series.reduce((s, a) => s + (p[a] || 0), 0));
    if (!totals.some((t) => t > 0)) {
      box.appendChild(el("p", { class: "empty" }, "Aucune requête sur la période."));
      table($("activity-table"), [], []);
      return;
    }

    const W = Math.max(320, box.clientWidth), H = 260;
    const m = { top: 12, right: 8, bottom: 28, left: 48 };
    const iw = W - m.left - m.right, ih = H - m.top - m.bottom;
    const max = niceMax(Math.max(...totals));
    const y = (v) => m.top + ih - (v / max) * ih;
    const band = iw / points.length;
    const barW = Math.max(2, Math.min(24, band * 0.68));
    const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img",
                               "aria-label": "Activité : requêtes par " + (hourly ? "heure" : "jour") + " et par action" });

    for (let i = 0; i <= 4; i++) {
      const v = (max / 4) * i, yy = Math.round(y(v)) + 0.5;
      root.appendChild(svg("line", { class: i === 0 ? "baseline" : "grid", x1: m.left, x2: W - m.right, y1: yy, y2: yy }));
      root.appendChild(svg("text", { x: m.left - 8, y: yy + 4, "text-anchor": "end" }, compact(v)));
    }
    const every = Math.max(1, Math.ceil(points.length / Math.max(1, Math.floor(iw / 64))));

    points.forEach((p, i) => {
      const cx = m.left + band * i + band / 2;
      let acc = 0;
      const visible = series.filter((a) => (p[a] || 0) > 0);
      visible.forEach((a, j) => {
        const v = p[a];
        const y0 = y(acc), y1 = y(acc + v);
        acc += v;
        const top = j === visible.length - 1;
        const h = Math.max(0, y0 - y1 - (j > 0 ? 2 : 0)); // espace de 2 px entre segments
        if (h <= 0) return;
        const shape = top
          ? svg("path", { d: roundedEnd(cx - barW / 2, y1, barW, h, "top", 4), fill: actionColor(a) })
          : svg("rect", { x: cx - barW / 2, y: y1, width: barW, height: h, fill: actionColor(a) });
        root.appendChild(shape);
      });
      if (i % every === 0) {
        root.appendChild(svg("text", { x: cx, y: H - 8, "text-anchor": "middle" }, bucketLabel(p.start, hourly, false)));
      }
      const hit = svg("rect", { class: "hit mark", x: m.left + band * i, y: m.top, width: band, height: ih,
                                 "aria-label": bucketLabel(p.start, hourly, true) + " : " + nf.format(totals[i]) + " requêtes" });
      hover(hit, () => bucketLabel(p.start, hourly, true), () =>
        [{ label: "Total", value: nf.format(totals[i]) }].concat(
          series.slice().reverse().map((a) => ({ label: ACTION_LABEL[a] || a, value: nf.format(p[a] || 0), color: actionColor(a) }))));
      root.insertBefore(hit, root.firstChild);
    });
    box.appendChild(root);

    table($("activity-table"),
      [{ label: hourly ? "Heure" : "Jour", value: (p) => bucketLabel(p.start, hourly, true) }]
        .concat(series.map((a) => ({ label: ACTION_LABEL[a] || a, num: true, value: (p) => nf.format(p[a] || 0) })))
        .concat([{ label: "Total", num: true, value: (p) => nf.format(series.reduce((s, a) => s + (p[a] || 0), 0)) }]),
      points.slice().reverse());
  }

  // ------------------------------------------------------- barres horizontales
  function renderHBars(box, rows, opts) {
    clear(box);
    if (!rows.length) { box.appendChild(el("p", { class: "empty" }, opts.empty)); return; }
    const W = Math.max(300, box.clientWidth);
    const rowH = 30, barH = 16;
    const labelW = Math.min(190, Math.max(90, Math.max(...rows.map((r) => opts.label(r).length)) * 7 + 12));
    const valueW = 64;
    const H = rows.length * rowH + 8;
    const iw = W - labelW - valueW;
    const max = Math.max(...rows.map(opts.total)) || 1;
    const x = (v) => (v / max) * iw;
    const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": opts.aria });
    root.appendChild(svg("line", { class: "baseline", x1: labelW + 0.5, x2: labelW + 0.5, y1: 0, y2: H }));

    rows.forEach((r, i) => {
      const cy = i * rowH + rowH / 2 + 4;
      const text = opts.label(r);
      const label = svg("text", { x: labelW - 10, y: cy + 4, "text-anchor": "end" },
        text.length > 26 ? text.slice(0, 25) + "…" : text);
      root.appendChild(label);
      let acc = 0;
      const parts = opts.parts(r).filter((p) => p.value > 0);
      parts.forEach((p, j) => {
        const x0 = labelW + 1 + x(acc) + (j > 0 ? 2 : 0);
        acc += p.value;
        const w = Math.max(0, labelW + 1 + x(acc) - x0);
        if (w <= 0) return;
        const last = j === parts.length - 1;
        root.appendChild(last
          ? svg("path", { d: roundedEnd(x0, cy - barH / 2, w, barH, "right", 4), fill: p.color })
          : svg("rect", { x: x0, y: cy - barH / 2, width: w, height: barH, fill: p.color }));
      });
      root.appendChild(svg("text", { class: "value", x: labelW + 1 + x(opts.total(r)) + 8, y: cy + 4 }, nf.format(opts.total(r))));
      const hit = svg("rect", { class: "hit mark", x: 0, y: i * rowH + 4, width: W, height: rowH,
                                 "aria-label": text + " : " + nf.format(opts.total(r)) });
      hover(hit, () => text, () => opts.tip(r));
      root.insertBefore(hit, root.firstChild);
    });
    box.appendChild(root);
  }

  function renderTypes(data) {
    const single = css("--c-single");
    renderHBars($("types-chart"), data.types, {
      empty: "Aucune donnée sensible détectée sur la période.",
      aria: "Occurrences par type de donnée sensible",
      label: (r) => r.label,
      total: (r) => r.occurrences,
      parts: (r) => [{ value: r.occurrences, color: single }],
      tip: (r) => [{ label: "Occurrences", value: nf.format(r.occurrences) },
                   { label: "Requêtes concernées", value: nf.format(r.requests) }],
    });
    table($("types-table"), [
      { label: "Type", value: (r) => r.label },
      { label: "Occurrences", num: true, value: (r) => nf.format(r.occurrences) },
      { label: "Requêtes concernées", num: true, value: (r) => nf.format(r.requests) },
    ], data.types);
  }

  function renderApps(data) {
    const actions = ["allow", "redact", "block"];
    const legend = $("apps-legend");
    clear(legend);
    for (const a of ["allow", "redact", "block"]) {
      const li = el("li"); li.appendChild(swatch(actionColor(a))); li.appendChild(document.createTextNode(ACTION_LABEL[a]));
      legend.appendChild(li);
    }
    const rows = data.apps.map((r) => ({ ...r, other: r.total - r.block - r.redact }));
    renderHBars($("apps-chart"), rows, {
      empty: "Aucune requête sur la période.",
      aria: "Requêtes par application et par action",
      label: (r) => r.app,
      total: (r) => r.total,
      parts: (r) => actions.map((a) => ({ value: a === "allow" ? r.other : r[a], color: actionColor(a) })),
      tip: (r) => [{ label: "Total", value: nf.format(r.total) },
                   { label: "Bloquées", value: nf.format(r.block), color: actionColor("block") },
                   { label: "Masquées", value: nf.format(r.redact), color: actionColor("redact") },
                   { label: "Autres", value: nf.format(r.other), color: actionColor("allow") }],
    });
    table($("apps-table"), [
      { label: "Application", value: (r) => r.app },
      { label: "Requêtes", num: true, value: (r) => nf.format(r.total) },
      { label: "Masquées", num: true, value: (r) => nf.format(r.redact) },
      { label: "Bloquées", num: true, value: (r) => nf.format(r.block) },
      { label: "Part bloquée", num: true, value: (r) => pf.format(r.total ? r.block / r.total : 0) },
    ], rows);
  }

  // ------------------------------------------------------------- indicateurs
  function delta(node, current, previous, upIsBad, label) {
    clear(node);
    if (previous === null || previous === undefined) return;
    if (previous === 0) { node.textContent = current ? "aucune donnée sur la période précédente" : ""; return; }
    const change = (current - previous) / previous;
    const span = el("span", {}, (change > 0 ? "▲ +" : change < 0 ? "▼ " : "") + pf.format(change));
    // upIsBad = null : variation neutre (ni bonne ni mauvaise), affichée sans couleur.
    if (change !== 0 && upIsBad !== null) span.className = (change > 0) === upIsBad ? "up-bad" : "down-good";
    node.appendChild(span);
    node.appendChild(document.createTextNode(" " + label));
  }

  function renderKpis(data) {
    const k = data.kpis, prev = k.previous;
    const vs = "vs période précédente";
    $("k-total").textContent = nf.format(k.total);
    delta($("k-total-d"), k.total, prev && prev.total, null, vs);
    $("k-sens").textContent = pf.format(k.sensitive_rate);
    $("k-sens-d").textContent = nf.format(k.sensitive) + " requêtes";
    $("k-redact").textContent = nf.format(k.redact);
    if (k.monitor) $("k-redact-d").textContent = nf.format(k.monitor) + " surveillées sans action";
    else delta($("k-redact-d"), k.redact, prev && prev.redact, null, vs);
    $("k-block").textContent = nf.format(k.block);
    delta($("k-block-d"), k.block, prev && prev.block, true, vs);
    $("k-lat").textContent = nf.format(k.latency_p95_ms) + " ms";
    $("k-lat-d").textContent = "médiane " + nf.format(k.latency_p50_ms) + " ms";
  }

  function renderUsers(data) {
    table($("users-table"), [
      { label: "Utilisateur", mono: true, value: (r) => r.user },
      { label: "Requêtes sensibles", num: true, value: (r) => nf.format(r.sensitive) },
      { label: "Masquées", num: true, value: (r) => nf.format(r.redact) },
      { label: "Bloquées", num: true, value: (r) => nf.format(r.block) },
    ], data.users);
  }

  function renderEvents(rows) {
    table($("events-table"), [
      { label: "Date", value: (r) => new Date(r.timestamp).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "medium" }) },
      { label: "Action", value: (r) => actionTag(r.action) },
      { label: "Application", value: (r) => r.app },
      { label: "Fournisseur", value: (r) => r.provider },
      { label: "Données", value: (r) => r.types.join(", ") || "–" },
      { label: "Utilisateur", mono: true, value: (r) => r.user },
    ], rows);
  }

  const CATEGORY = { assistant: "Assistant", api: "API", code: "Code", traduction: "Traduction", ecriture: "Écriture",
                     transcription: "Transcription", image: "Image", recherche: "Recherche", plateforme: "Plateforme" };

  function status(ok, yes, no) {
    return el("span", { class: "status " + (ok ? "good" : "bad") }, (ok ? "✓ " : "! ") + (ok ? yes : no));
  }

  function renderDiscovery(d) {
    const box = $("discovery-table");
    const review = $("discovery-review");
    clear(review);
    if (!d || !d.available) {
      clear(box);
      box.appendChild(el("p", { class: "empty" }, "Aucun repérage pour l'instant."));
      const p = el("p", { class: "hint" }, "Lancez sur un journal DNS, proxy ou pare-feu : ");
      p.appendChild(el("code", {}, "python -m dlp_admin.discovery access.log"));
      review.appendChild(p);
      $("discovery-sub").textContent = "D'après les journaux DNS, proxy ou pare-feu";
      return;
    }
    $("discovery-sub").textContent = nf.format(d.services.length) + " service(s) sur " + nf.format(d.clients_using_ai)
      + " poste(s) · " + nf.format(d.uncovered) + " non couvert(s) par l'extension · analyse du "
      + new Date(d.generated_at).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" });
    table(box, [
      { label: "Service", value: (r) => r.name },
      { label: "Catégorie", value: (r) => CATEGORY[r.category] || r.category },
      { label: "Postes", num: true, value: (r) => nf.format(r.clients) },
      { label: "Requêtes", num: true, value: (r) => nf.format(r.requests) },
      { label: "Extension", value: (r) => status(r.covered, "couvert", "non couvert") },
    ], d.services);
    if (d.to_review && d.to_review.length) {
      review.appendChild(el("p", { class: "hint" }, "Domaines à examiner (absents du catalogue) : "
        + d.to_review.slice(0, 8).map((x) => x.domain).join(", ")));
    }
  }

  function renderDevices(d) {
    if (!d) return;
    $("devices-sub").textContent = nf.format(d.total) + " poste(s) · " + nf.format(d.active) + " actif(s) · "
      + nf.format(d.silent) + " silencieux depuis plus de " + d.silent_after_min + " min · "
      + nf.format(d.managed) + " géré(s) par l'organisation";
    table($("devices-table"), [
      { label: "État", value: (r) => status(!r.silent, "actif", "silencieux") },
      { label: "Dernier signal", value: (r) => r.minutes_ago < 1 ? "à l'instant" : "il y a " + nf.format(r.minutes_ago) + " min" },
      { label: "Poste", mono: true, value: (r) => r.device_id.slice(0, 8) },
      { label: "Utilisateur", mono: true, value: (r) => r.user },
      { label: "Réglages", value: (r) => r.managed ? "imposés" : "manuels" },
    ], d.devices);
  }

  function fillSelect(id, values, current, labelFn) {
    const sel = $(id);
    const keep = sel.options[0];
    clear(sel);
    sel.appendChild(keep);
    const all = values.includes(current) || !current ? values : values.concat([current]);
    for (const v of all) {
      const o = el("option", { value: v }, labelFn ? labelFn(v) : v);
      if (v === current) o.selected = true;
      sel.appendChild(o);
    }
  }

  function renderAll() {
    if (!lastSummary) return;
    const d = lastSummary;
    fillSelect("f-app", d.options.apps, state.app);
    fillSelect("f-provider", d.options.providers, state.provider);
    fillSelect("f-action", d.options.actions, state.action, (a) => ACTION_LABEL[a] || a);
    renderKpis(d);
    renderActivity(d);
    renderTypes(d);
    renderApps(d);
    renderUsers(d);
    if (lastEvents) renderEvents(lastEvents);
    renderDiscovery(lastDiscovery);
    renderDevices(lastDevices);
    const src = d.source || {};
    $("source").textContent = "Source : " + (src.file || "?") + (src.exists ? "" : " (fichier introuvable)")
      + (src.invalid_lines ? " · " + src.invalid_lines + " ligne(s) illisible(s) ignorée(s)" : "");
  }

  // -------------------------------------------------------------- chargement
  function query() {
    const q = new URLSearchParams({ period: state.period, tz: String(tz) });
    for (const k of ["app", "provider", "action"]) if (state[k]) q.set(k, state[k]);
    return q;
  }

  async function load() {
    const content = $("content");
    content.classList.add("loading");
    const q = query();
    try {
      const [s, e, disc, dev] = await Promise.all([
        fetch("/api/summary?" + q, { credentials: "same-origin" }),
        fetch("/api/events?" + q + "&limit=100", { credentials: "same-origin" }),
        fetch("/api/discovery", { credentials: "same-origin" }),
        fetch("/api/devices", { credentials: "same-origin" }),
      ]);
      lastDiscovery = disc.ok ? await disc.json() : null;
      lastDevices = dev.ok ? await dev.json() : null;
      if (s.status === 401 || e.status === 401) throw new Error("Session expirée : rechargez la page pour vous reconnecter.");
      if (!s.ok || !e.ok) throw new Error("Erreur du serveur (" + s.status + ").");
      lastSummary = await s.json();
      lastEvents = await e.json();
      $("error").hidden = true;
      renderAll();
      $("updated").textContent = "Mis à jour à " + new Date().toLocaleTimeString("fr-FR");
    } catch (err) {
      const banner = $("error");
      banner.textContent = err.message || "Impossible de charger les données.";
      banner.hidden = false;
    } finally {
      content.classList.remove("loading");
    }
  }

  function syncUrl() {
    const q = new URLSearchParams();
    if (state.period !== "7d") q.set("period", state.period);
    for (const k of ["app", "provider", "action"]) if (state[k]) q.set(k, state[k]);
    history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : ""));
  }

  function setPeriod(p) {
    state.period = p;
    for (const b of document.querySelectorAll(".seg button")) b.setAttribute("aria-checked", String(b.dataset.period === p));
  }

  function schedule() {
    clearInterval(timer);
    if ($("auto").checked) timer = setInterval(() => { if (!document.hidden) load(); }, 15000);
  }

  // ------------------------------------------------------------- démarrage
  for (const b of document.querySelectorAll(".seg button")) {
    b.addEventListener("click", () => { setPeriod(b.dataset.period); syncUrl(); load(); });
  }
  for (const [id, key] of [["f-app", "app"], ["f-provider", "provider"], ["f-action", "action"]]) {
    $(id).addEventListener("change", (e) => { state[key] = e.target.value; syncUrl(); load(); });
  }
  $("auto").addEventListener("change", schedule);
  window.addEventListener("scroll", hideTip, { passive: true });
  let resizeFrame = null;
  new ResizeObserver(() => {
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(renderAll);
  }).observe($("content"));
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", renderAll);

  setPeriod(state.period);
  load();
  schedule();
})();
