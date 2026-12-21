/* DaLoP IA — site vitrine. Aucun traceur, aucun appel réseau : tout se passe dans la page. */
(function () {
  "use strict";
  var still = window.matchMedia("(prefers-reduced-motion: reduce)");
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  // ---------------------------------------------------------------- menu mobile
  var menu = document.querySelector(".menu");
  var nav = document.getElementById("nav");
  if (menu && nav) {
    menu.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      menu.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // ---------------------------------------------------------------- bandeau de jetons
  var track = document.querySelector(".tokbar .track");
  if (track) {
    var words = track.getAttribute("data-words").split("|");
    var one = words.map(function (w) { return "<span>" + esc(w) + "</span>"; }).join("");
    track.innerHTML = one + one;
  }

  // ---------------------------------------------------------------- scène du héros
  var scene = document.querySelector(".scene");
  var data = document.getElementById("scenes");
  if (scene && data) {
    var S = JSON.parse(data.textContent);
    var composer = scene.querySelector(".composer .txt");
    var scan = scene.querySelector(".composer .scan");
    var send = scene.querySelector(".composer .send");
    var bubble = scene.querySelector(".bubble");
    var bubbleTxt = scene.querySelector(".bubble .txt");
    var reply = scene.querySelector(".reply");
    var badge = scene.querySelector(".badge-out");
    var badgeTxt = scene.querySelector(".badge-out .txt");
    var tabs = Array.prototype.slice.call(document.querySelectorAll(".scene-tabs button"));
    var timers = [], current = 0;
    function later(fn, ms) { timers.push(setTimeout(fn, ms)); }
    function clear() { timers.forEach(clearTimeout); timers = []; }
    function html(segs, upto, mode) {
      var out = "", n = 0;
      segs.forEach(function (s) {
        var text = s[0], left = upto - n;
        if (left <= 0) return;
        var shown = text.slice(0, left);
        n += text.length;
        if (s[1]) {
          if (mode === "tk") out += '<span class="sv tk">' + esc(s[1]) + "</span>";
          else out += '<span class="sv' + (mode === "hit" ? " hit" : "") + '">' + esc(shown) + "</span>";
        } else out += esc(shown);
      });
      return out;
    }
    function total(segs) { return segs.reduce(function (a, s) { return a + s[0].length; }, 0); }
    function finalState(k) {
      var sc = S[k];
      composer.innerHTML = "";
      bubbleTxt.innerHTML = html(sc.segs, 1e9, "tk");
      bubble.classList.add("on"); reply.classList.add("on");
      badgeTxt.innerHTML = sc.toast; badge.classList.add("on");
    }
    function select(k) { tabs.forEach(function (t, i) { t.setAttribute("aria-pressed", i === k ? "true" : "false"); }); current = k; }
    function play(k) {
      clear(); select(k);
      var sc = S[k], len = total(sc.segs);
      bubble.classList.remove("on"); reply.classList.remove("on"); badge.classList.remove("on");
      scan.classList.remove("go");
      if (still.matches) { finalState(k); return; }
      composer.innerHTML = '<span class="caret"></span>';
      var step = Math.max(14, Math.min(30, 2600 / len)), t = 300;
      for (var i = 1; i <= len; i++) (function (i) { later(function () { composer.innerHTML = html(sc.segs, i, "") + '<span class="caret"></span>'; }, t + i * step); })(i);
      t += len * step + 500;
      later(function () { send.classList.add("press"); composer.innerHTML = html(sc.segs, len, ""); }, t);
      later(function () { send.classList.remove("press"); scan.classList.add("go"); }, t + 160);
      later(function () { composer.innerHTML = html(sc.segs, len, "hit"); }, t + 500);
      later(function () { composer.innerHTML = html(sc.segs, len, "tk"); }, t + 1300);
      later(function () {
        bubbleTxt.innerHTML = html(sc.segs, len, "tk"); composer.innerHTML = "";
        scan.classList.remove("go"); bubble.classList.add("on");
        badgeTxt.innerHTML = sc.toast; badge.classList.add("on");
      }, t + 2200);
      later(function () { reply.classList.add("on"); }, t + 2700);
      later(function () { play((k + 1) % S.length); }, t + 7600);
    }
    tabs.forEach(function (b, i) { b.addEventListener("click", function () { play(i); }); });
    if (still.addEventListener) still.addEventListener("change", function () { play(current); });
    play(0);
  }

  // ---------------------------------------------------------------- démo « Essayez »
  var input = document.getElementById("try-in");
  if (input) {
    var out = document.getElementById("try-out");
    var found = document.getElementById("try-found");
    var labels = JSON.parse(document.getElementById("try-labels").textContent);
    function luhn(d) { var s = 0, alt = false; for (var i = d.length - 1; i >= 0; i--) { var n = +d[i]; if (alt) { n *= 2; if (n > 9) n -= 9; } s += n; alt = !alt; } return s % 10 === 0; }
    function ribOk(b, g, c, k) { var r = (89 * Number(b) + 15 * Number(g) + 3 * Number(c)) % 97; return 97 - r === Number(k); }
    var U = { "zéro": 0, "zero": 0, "un": 1, "une": 1, "one": 1, "deux": 2, "two": 2, "trois": 3, "three": 3, "quatre": 4, "four": 4, "cinq": 5, "five": 5, "six": 6, "sept": 7, "seven": 7, "huit": 8, "eight": 8, "neuf": 9, "nine": 9,
      "dix": 10, "ten": 10, "onze": 11, "eleven": 11, "douze": 12, "twelve": 12, "treize": 13, "thirteen": 13, "quatorze": 14, "fourteen": 14, "quinze": 15, "fifteen": 15, "seize": 16, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
      "vingt": 20, "vingts": 20, "twenty": 20, "trente": 30, "thirty": 30, "quarante": 40, "forty": 40, "cinquante": 50, "fifty": 50, "soixante": 60, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90 };
    function wordValue(w) {
      var parts = w.toLowerCase().split(/-/).filter(function (p) { return p && p !== "et"; });
      if (!parts.length) return null;
      var sum = 0;
      for (var i = 0; i < parts.length; i++) {
        var p = parts[i];
        if (!(p in U)) return null;
        if (p === "quatre" && (parts[i + 1] === "vingt" || parts[i + 1] === "vingts")) { sum += 80; i++; continue; }
        sum += U[p];
      }
      return sum < 100 ? sum : null;
    }
    var RULES = [
      ["SECRET", /\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,})\b/g],
      ["EMAIL", /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g],
      ["RIB", /\b(\d{5})[\s-]?(\d{5})[\s-]?(\d{11})[\s-]?(\d{2})\b/g, function (m) { return ribOk(m[1], m[2], m[3], m[4]); }],
      ["CARTE", /\b[2-6]\d{3}(?:[ -]?\d{4}){2}[ -]?\d{1,7}\b/g, function (m) { var d = m[0].replace(/\D/g, ""); return d.length >= 13 && d.length <= 19 && luhn(d); }],
      ["MONTANT", /\b(?:\d{1,3}(?:[ .\u00a0\u202f,]\d{3})+|\d{4,})\s?(?:FCFA|F\s?CFA|XAF|francs?)\b/gi],
      ["TELEPHONE", /(?:\+?237[\s.-]?)?\b6[5-9]\d(?:[\s.-]?\d{2}){3}\b/g]
    ];
    function spelled(text, taken) {
      var re = /[A-Za-zÀ-ÿ]+(?:-[A-Za-zÀ-ÿ]+)*/g, m, run = [], res = [];
      function flush() {
        if (run.length >= 4) {
          var digits = run.map(function (r) { return String(r.v); }).join("");
          if (digits.length >= 8) res.push([run[0].s, run[run.length - 1].e]);
        }
        run = [];
      }
      while ((m = re.exec(text))) {
        var v = wordValue(m[0]);
        if (v === null) { if (!/^et$/i.test(m[0])) flush(); continue; }
        var gap = run.length ? text.slice(run[run.length - 1].e, m.index) : "";
        if (run.length && !/^[\s,;.]*$/.test(gap)) flush();
        run.push({ s: m.index, e: m.index + m[0].length, v: v });
      }
      flush();
      return res.filter(function (r) { return !taken(r[0], r[1]); });
    }
    function mask(text) {
      var hits = [];
      function taken(s, e) { return hits.some(function (h) { return s < h.e && e > h.s; }); }
      RULES.forEach(function (rule) {
        var m; rule[1].lastIndex = 0;
        while ((m = rule[1].exec(text))) {
          var s = m.index, e = s + m[0].length;
          if (taken(s, e)) continue;
          if (rule[2] && !rule[2](m)) continue;
          hits.push({ s: s, e: e, t: rule[0], v: m[0] });
        }
      });
      spelled(text, taken).forEach(function (r) { hits.push({ s: r[0], e: r[1], t: "TELEPHONE", v: text.slice(r[0], r[1]) }); });
      hits.sort(function (a, b) { return a.s - b.s; });
      var seen = {}, count = {}, html = "", pos = 0, kinds = {};
      hits.forEach(function (h) {
        var key = h.t + "|" + h.v.replace(/\W/g, "");
        if (!seen[key]) { count[h.t] = (count[h.t] || 0) + 1; seen[key] = "[" + h.t + "_" + count[h.t] + "]"; }
        kinds[h.t] = (kinds[h.t] || 0) + 1;
        html += esc(text.slice(pos, h.s)) + '<span class="tok">' + seen[key] + "</span>";
        pos = h.e;
      });
      html += esc(text.slice(pos));
      return { html: html, kinds: kinds, n: hits.length };
    }
    function run() {
      var r = mask(input.value);
      out.innerHTML = r.html || '<span class="muted">' + esc(labels.empty) + "</span>";
      found.innerHTML = r.n ? Object.keys(r.kinds).map(function (k) { return "<span>" + esc(labels[k] || k) + "<b>×" + r.kinds[k] + "</b></span>"; }).join("") : "<span>" + esc(labels.none) + "</span>";
    }
    input.addEventListener("input", run);
    Array.prototype.forEach.call(document.querySelectorAll(".samples button"), function (b) {
      b.addEventListener("click", function () { input.value = b.getAttribute("data-text"); run(); input.focus(); });
    });
    run();
  }

  // ---------------------------------------------------------------- formulaire de contact
  var form = document.querySelector("form.contact");
  if (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (!form.reportValidity()) return;
      var dataF = new FormData(form), lines = [];
      form.querySelectorAll("[name]").forEach(function (field) {
        var value = (dataF.get(field.name) || "").toString().trim();
        if (value) lines.push(field.getAttribute("data-label") + " : " + value);
      });
      var subject = form.getAttribute("data-subject") + " — " + (dataF.get("organisation") || "");
      window.location.href = "mailto:" + form.getAttribute("data-to") + "?subject=" + encodeURIComponent(subject) + "&body=" + encodeURIComponent(lines.join("\n"));
    });
  }
})();
