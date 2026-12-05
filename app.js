
(function () {
  "use strict";

  var CATS = {
    seisme:      { nom: "Séismes",       couleur: "#7A4B2A" },
    catastrophe: { nom: "Catastrophes",  couleur: "#A8681A" },
    politique:   { nom: "Politique",     couleur: "#8C2F2F" },
    meteo:       { nom: "Météo",         couleur: "#1F4E6B" },
    repere:      { nom: "Points chauds", couleur: "#2C5F45" },
    sanctions:   { nom: "Sanctions",     couleur: "#5B3E7A" }
  };
  var ORDRE = ["repere", "politique", "seisme", "catastrophe", "meteo", "sanctions"];

  var etat = { actifs: {}, q: "", tout: [], carte: null, marqueurs: {}, cartes: {} };
  ORDRE.forEach(function (c) { etat.actifs[c] = true; });

  var el = {
    chips: document.getElementById("chips"),
    liste: document.getElementById("liste"),
    compte: document.getElementById("compte"),
    q: document.getElementById("q"),
    maj: document.getElementById("maj"),
    pastille: document.getElementById("pastille"),
    horloge: document.getElementById("horloge"),
    actu: document.getElementById("actu"),
    chiffres: document.getElementById("chiffres"),
    legende: document.getElementById("legende"),
    note: document.getElementById("note-bas")
  };

  /* ---------- utilitaires ---------- */
  function echappe(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function dateLisible(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    if (isNaN(d)) return "";
    return new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(d);
  }
  function depuis(iso) {
    if (!iso) return "relevé en attente";
    var d = new Date(iso);
    if (isNaN(d)) return "relevé en attente";
    var min = Math.round((Date.now() - d.getTime()) / 60000);
    if (min < 1) return "à l’instant";
    if (min < 60) return "il y a " + min + " min";
    var h = Math.round(min / 60);
    if (h < 24) return "il y a " + h + " h";
    var j = Math.round(h / 24);
    return "il y a " + j + " j";
  }
  function horloge() {
    if (!el.horloge) return;
    el.horloge.textContent = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(new Date());
  }

  /* ---------- carte ---------- */
  function initCarte() {
    etat.carte = L.map("carte", { zoomControl: true, minZoom: 2, maxZoom: 9, worldCopyJump: true, attributionControl: true })
      .setView([24, 12], 2);
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 9, attribution: "Esri, HERE, Garmin, &copy; OpenStreetMap contributors"
    }).addTo(etat.carte);
  }

  /* ---------- rendu ---------- */
  function tousEvenements() {
    return etat.tout;
  }

  function filtres() {
    var q = etat.q.trim().toLowerCase();
    return tousEvenements().filter(function (e) {
      if (!etat.actifs[e.cat]) return false;
      if (!q) return true;
      return (e.titre + " " + (e.resume || "") + " " + (e.source || "")).toLowerCase().indexOf(q) !== -1;
    });
  }

  function trier(liste) {
    return liste.slice().sort(function (a, b) {
      var pa = a.cat === "catastrophe" ? 0 : (a.cat === "politique" ? 1 : 2);
      var pb = b.cat === "catastrophe" ? 0 : (b.cat === "politique" ? 1 : 2);
      if (pa !== pb) return pa - pb;
      var ta = a.temps ? new Date(a.temps).getTime() : -1;
      var tb = b.temps ? new Date(b.temps).getTime() : -1;
      if (ta !== tb) return tb - ta;
      return String(a.titre).localeCompare(String(b.titre), "fr");
    });
  }

  function dessinerChips() {
    var html = "";
    ORDRE.forEach(function (c) {
      var n = etat.tout.filter(function (e) { return e.cat === c; }).length;
      html += '<button class="chip" type="button" data-cat="' + c + '" aria-pressed="' + (etat.actifs[c] ? "true" : "false") + '">' +
        '<i style="background:' + CATS[c].couleur + '"></i>' + CATS[c].nom + " <b>" + n + "</b></button>";
    });
    el.chips.innerHTML = html;
    Array.prototype.forEach.call(el.chips.querySelectorAll(".chip"), function (b) {
      b.addEventListener("click", function () {
        var c = b.getAttribute("data-cat");
        etat.actifs[c] = !etat.actifs[c];
        b.setAttribute("aria-pressed", etat.actifs[c] ? "true" : "false");
        dessinerListe(); dessinerMarqueurs();
      });
    });
  }

  function dessinerListe() {
    var liste = trier(filtres());
    el.compte.textContent = liste.length + (liste.length > 1 ? " entrées" : " entrée");
    if (!liste.length) {
      el.liste.innerHTML = '<li class="vide">Aucune entrée ne correspond. Essayez un autre mot ou réactivez une catégorie.</li>';
      return;
    }
    var html = "";
    liste.forEach(function (e) {
      html += '<li class="card" data-id="' + echappe(e.id) + '" tabindex="0">' +
        '<div class="row"><span class="tag" style="color:' + CATS[e.cat].couleur + '">' + CATS[e.cat].nom + "</span>" +
        "<time>" + echappe(e.temps ? dateLisible(e.temps) : "repère") + "</time></div>" +
        "<h3>" + echappe(e.titre) + "</h3>" +
        (e.resume ? "<p>" + echappe(e.resume) + "</p>" : "") +
        (e.url ? '<a class="src" href="' + echappe(e.url) + '" target="_blank" rel="noopener">' + echappe(e.source || "Source") + "</a>" : "") +
        "</li>";
    });
    el.liste.innerHTML = html;
    Array.prototype.forEach.call(el.liste.querySelectorAll(".card"), function (c) {
      var id = c.getAttribute("data-id");
      function ouvrir() { focusEvenement(id); }
      c.addEventListener("click", function (ev) {
        if (ev.target.tagName === "A") return;
        ouvrir();
      });
      c.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); ouvrir(); } });
    });
  }

  function dessinerMarqueurs() {
    if (!etat.carte) return;
    Object.keys(etat.marqueurs).forEach(function (id) { etat.carte.removeLayer(etat.marqueurs[id]); });
    etat.marqueurs = {};
    filtres().forEach(function (e) {
      if (typeof e.lat !== "number" || typeof e.lon !== "number") return;
      var c = CATS[e.cat].couleur;
      var r = 6;
      if (e.cat === "seisme" && e.gravite) r = Math.max(4, Math.min(15, 3 + e.gravite * 1.7));
      if (e.cat === "catastrophe" && e.gravite) r = 6 + e.gravite * 2.2;
      var m = L.circleMarker([e.lat, e.lon], { radius: r, color: c, weight: 1.4, fillColor: c, fillOpacity: 0.42, opacity: 0.95 });
      m.bindPopup("<strong>" + echappe(e.titre) + "</strong><span>" + echappe(e.resume || "") + "</span>" +
        (e.url ? '<a href="' + echappe(e.url) + '" target="_blank" rel="noopener">' + echappe(e.source || "Source") + "</a>" : ""));
      m.on("click", function () {
        Array.prototype.forEach.call(el.liste.querySelectorAll(".card"), function (x) { x.classList.remove("actif"); });
        var card = etat.cartes[e.id];
        if (card) { card.classList.add("actif"); card.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
      });
      m.addTo(etat.carte);
      etat.marqueurs[e.id] = m;
    });
  }

  function focusEvenement(id) {
    var e = null;
    for (var i = 0; i < etat.tout.length; i++) if (etat.tout[i].id === id) { e = etat.tout[i]; break; }
    if (!e || !etat.carte) return;
    Array.prototype.forEach.call(el.liste.querySelectorAll(".card"), function (x) { x.classList.remove("actif"); });
    etat.cartes = {};
    Array.prototype.forEach.call(el.liste.querySelectorAll(".card"), function (x) { etat.cartes[x.getAttribute("data-id")] = x; });
    if (etat.cartes[id]) etat.cartes[id].classList.add("actif");
    if (typeof e.lat === "number" && typeof e.lon === "number") {
      etat.carte.flyTo([e.lat, e.lon], Math.max(etat.carte.getZoom(), 4), { duration: 0.9 });
      var m = etat.marqueurs[id];
      if (m) setTimeout(function () { m.openPopup(); }, 950);
    }
  }

  function dessinerActu(articles) {
    if (!articles || !articles.length) {
      el.actu.innerHTML = '<li class="vide">Les titres arriveront au premier relevé.</li>';
      return;
    }
    var html = "";
    articles.slice(0, 16).forEach(function (a) {
      html += '<li><a href="' + echappe(a.url) + '" target="_blank" rel="noopener">' + echappe(a.titre) + "</a>" +
        '<div class="meta"><span>' + echappe(a.source || "") + "</span><span>" + echappe(a.temps ? dateLisible(a.temps) : "") + "</span></div></li>";
    });
    el.actu.innerHTML = html;
  }

  function dessinerChiffres() {
    function n(cat) { return etat.tout.filter(function (e) { return e.cat === cat; }).length; }
    var lignes = [
      ["Points chauds", n("repere")],
      ["Séismes (24 h)", n("seisme")],
      ["Catastrophes", n("catastrophe")],
      ["Alertes météo", n("meteo")],
      ["Régimes de sanctions", n("sanctions")],
      ["Entrées à l’écran", filtres().length]
    ];
    el.chiffres.innerHTML = lignes.map(function (l) {
      return "<div><dt>" + l[0] + "</dt><dd>" + l[1] + "</dd></div>";
    }).join("");
  }

  function dessinerLegende() {
    el.legende.innerHTML = ORDRE.map(function (c) {
      return '<li><i style="background:' + CATS[c].couleur + '"></i>' + CATS[c].nom + "</li>";
    }).join("");
  }

  function etatPastille(iso) {
    if (!iso) { el.pastille.className = "dot vieille"; return; }
    var min = (Date.now() - new Date(iso).getTime()) / 60000;
    el.pastille.className = "dot" + (min > 180 ? " morte" : min > 75 ? " vieille" : "");
  }

  /* ---------- donnees ---------- */
  function normaliser(brut) {
    var out = [];
    (brut.events || []).forEach(function (e, i) {
      out.push({
        id: e.id || "ev-" + i,
        cat: CATS[e.cat] ? e.cat : "repere",
        titre: e.titre || "Sans titre",
        resume: e.resume || "",
        lat: typeof e.lat === "number" ? e.lat : null,
        lon: typeof e.lon === "number" ? e.lon : null,
        temps: e.temps || null,
        gravite: e.gravite || 0,
        url: e.url || "",
        source: e.source || ""
      });
    });
    return out;
  }

  function charger() {
    var base = "";
    Promise.all([
      fetch(base + "data/events.json", { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error("events"); return r.json(); }).catch(function () { return { events: [], news: [], updated_at: null, avertissements: ["direct"] }; }),
      fetch(base + "data/reperes.json", { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error("reperes"); return r.json(); }).catch(function () { return { hotspots: [], sanctions: [] }; })
    ]).then(function (res) {
      var live = res[0], rep = res[1];
      if (etat.derniereMaj && live.updated_at === etat.derniereMaj) {
        el.maj.textContent = "Données " + depuis(live.updated_at);
        return;
      }
      etat.derniereMaj = live.updated_at;
      var evts = normaliser(live);

      (rep.hotspots || []).forEach(function (h, i) {
        evts.push({ id: "repere-" + i, cat: "repere", titre: h.nom, resume: h.texte, lat: h.lat, lon: h.lon, temps: null, gravite: 0, url: h.source, source: "Repère éditorial" });
      });
      (rep.sanctions || []).forEach(function (s, i) {
        evts.push({ id: "sanction-" + i, cat: "sanctions", titre: s.nom, resume: s.texte, lat: s.lat, lon: s.lon, temps: null, gravite: 0, url: s.source, source: "Repère éditorial" });
      });

      etat.tout = evts;

      if (live.updated_at) {
        el.maj.textContent = "Données " + depuis(live.updated_at);
      } else {
        el.maj.textContent = "Premier relevé en cours";
      }
      etatPastille(live.updated_at);
      if (live.avertissements && live.avertissements.length) {
        el.note.textContent = "Certaines sources n’ont pas répondu à ce relevé : les entrées correspondantes peuvent manquer.";
      } else {
        el.note.textContent = "Chaque entrée renvoie à sa source. Les repères éditoriaux ne sont pas des dépêches : ils situent un conflit ou un régime de sanctions.";
      }

      dessinerChips();
      dessinerLegende();
      dessinerListe();
      dessinerMarqueurs();
      dessinerChiffres();
      dessinerActu(live.news || []);
    });
  }

  /* ---------- demarrage ---------- */
  document.addEventListener("DOMContentLoaded", function () {
    initCarte();
    horloge();
    setInterval(horloge, 1000);
    el.q.addEventListener("input", function () {
      etat.q = el.q.value;
      dessinerListe(); dessinerMarqueurs(); dessinerChiffres();
    });
    var btnPlein = document.getElementById("plein");
    function basculerPlein(forcer) {
      var col = document.getElementById("carte-col");
      var ouvert = typeof forcer === "boolean" ? forcer : !col.classList.contains("plein");
      col.classList.toggle("plein", ouvert);
      document.body.classList.toggle("plein-ouvert", ouvert);
      btnPlein.setAttribute("aria-pressed", ouvert ? "true" : "false");
      btnPlein.textContent = ouvert ? "Quitter" : "Plein écran";
      setTimeout(function () { etat.carte.invalidateSize(); }, 200);
    }
    if (btnPlein) btnPlein.addEventListener("click", function () { basculerPlein(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") basculerPlein(false);
    });

    charger();
    setInterval(charger, 60 * 1000);
  });
})();
