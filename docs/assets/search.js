/* SITE-228 : recherche plein texte statique du site.
   L'index (search-index.json, meme origine, meme langue) est charge une
   fois, puis toute la recherche se fait dans le navigateur du visiteur :
   aucune requete de recherche n'est envoyee a un serveur ni a un tiers. */
(function () {
  "use strict";
  var form = document.getElementById("search-form");
  var input = document.getElementById("search-input");
  var statut = document.getElementById("search-status");
  var liste = document.getElementById("search-results");
  var cfg = window.SEARCH_CFG || {};
  var index = null, charge = false, promesse = null;

  function plier(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }
  function echapper(s) {
    return s.replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function charger() {
    if (charge) return Promise.resolve(index);
    if (promesse) return promesse;  // un seul chargement, partage par tous les appels
    promesse = fetch("search-index.json", { credentials: "omit" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (data) {
        index = data;
        data.entries.forEach(function (e) {
          e._n = plier(e.t + " \n " + e.h + " \n " + e.x);
          e._nt = plier(e.t); e._nh = plier(e.h);
        });
        charge = true;
        if (statut && cfg.meta) {
          statut.textContent = cfg.meta.replace("{pages}", data.pages).replace("{sections}", data.sections);
        }
        return index;
      })
      .catch(function () {
        promesse = null;
        if (statut) statut.textContent = cfg.error || "Search index unavailable.";
        return null;
      });
    return promesse;
  }
  function extrait(e, jetons) {
    var texte = e.x, bas = plier(texte), pos = -1, jetonPos = "";
    jetons.forEach(function (j) {
      var p = bas.indexOf(j);
      if (p >= 0 && (pos < 0 || p < pos)) { pos = p; jetonPos = j; }
    });
    if (pos < 0) pos = 0;
    var debut = Math.max(0, pos - 90), fin = Math.min(texte.length, pos + jetonPos.length + 130);
    var morceau = (debut > 0 ? "… " : "") + texte.slice(debut, fin) + (fin < texte.length ? " …" : "");
    var html = echapper(morceau), plie = plier(html);
    // Surlignage sur la forme pliee, reinjecte dans le HTML echappe.
    jetons.slice().sort(function (a, b) { return b.length - a.length; }).forEach(function (j) {
      if (!j) return;
      var out = "", i = 0, pj = plier(j);
      plie = plier(html);
      while (true) {
        var p = plie.indexOf(pj, i);
        if (p < 0) { out += html.slice(i); break; }
        out += html.slice(i, p) + "<mark>" + html.slice(p, p + j.length) + "</mark>";
        i = p + j.length;
      }
      html = out;
    });
    return html;
  }
  function rechercher(q) {
    if (!index) return;
    var jetons = plier(q).split(/\s+/).filter(function (t) { return t.length > 0; });
    liste.innerHTML = "";
    if (!jetons.length) { if (cfg.meta) statut.textContent = cfg.meta.replace("{pages}", index.pages).replace("{sections}", index.sections); return; }
    var resultats = [];
    index.entries.forEach(function (e) {
      var score = 0, ok = true;
      jetons.forEach(function (j) {
        if (e._n.indexOf(j) < 0) { ok = false; return; }
        if (e._nt.indexOf(j) >= 0) score += 10;
        if (e._nh.indexOf(j) >= 0) score += 6;
        var n = 0, p = 0;
        while ((p = e._n.indexOf(j, p)) >= 0 && n < 4) { n++; p += j.length; }
        score += n;
      });
      if (ok) resultats.push({ e: e, score: score });
    });
    resultats.sort(function (a, b) { return b.score - a.score; });
    var total = resultats.length;
    resultats = resultats.slice(0, 30);
    statut.textContent = total
      ? (cfg.found || "{n} results").replace("{n}", total)
      : (cfg.none || "No result");
    resultats.forEach(function (r) {
      var e = r.e;
      var li = document.createElement("li");
      li.className = "search-result";
      var lien = e.u + (e.a ? "#" + e.a : "");
      li.innerHTML = '<p class="search-result-page"></p><h3><a></a></h3><p class="search-result-text"></p>';
      li.querySelector(".search-result-page").textContent = e.t;
      var a = li.querySelector("a");
      a.href = lien;
      a.textContent = e.h || e.t;
      li.querySelector(".search-result-text").innerHTML = extrait(e, jetons);
      liste.appendChild(li);
    });
  }
  var minuteur = null;
  function lancer() {
    charger().then(function (idx) { if (idx) rechercher(input.value.trim()); });
  }
  if (form) form.addEventListener("submit", function (ev) { ev.preventDefault(); lancer(); });
  if (input) {
    input.addEventListener("input", function () {
      clearTimeout(minuteur);
      minuteur = setTimeout(lancer, 140);
    });
    input.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") { input.value = ""; rechercher(""); }
    });
    var q = new URLSearchParams(window.location.search).get("q");
    if (q) { input.value = q; lancer(); }
    else charger();
  }
})();
