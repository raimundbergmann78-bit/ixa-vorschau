// Sprachumschaltung, Handy-Menü und Formularversand.
// Die Texte selbst stehen in sprachen.js.

(function () {
  var STANDARD = "de";
  var ERLAUBT = ["de", "ro", "en"];

  // Welche Sprache beim Laden? 1. Adresse (?lang=ro)  2. gemerkte Wahl  3. Browsersprache  4. Deutsch
  function startSprache() {
    var ausAdresse = new URLSearchParams(location.search).get("lang");
    if (ERLAUBT.indexOf(ausAdresse) !== -1) return ausAdresse;

    try {
      var gemerkt = localStorage.getItem("sprache");
      if (ERLAUBT.indexOf(gemerkt) !== -1) return gemerkt;
    } catch (e) { /* Speicher gesperrt: egal */ }

    var browser = (navigator.language || "").slice(0, 2).toLowerCase();
    return ERLAUBT.indexOf(browser) !== -1 ? browser : STANDARD;
  }

  // Alle Elemente mit data-i18n="schlüssel" bekommen den Text der gewählten Sprache.
  function setzeSprache(sprache) {
    var texte = TEXTE[sprache];
    document.documentElement.lang = sprache;

    document.querySelectorAll("[data-i18n]").forEach(function (element) {
      var text = texte[element.getAttribute("data-i18n")];
      if (text !== undefined) element.textContent = text;
    });

    // WhatsApp-Links öffnen den Chat mit einem fertigen ersten Satz in der gewählten Sprache
    document.querySelectorAll("[data-wa]").forEach(function (link) {
      link.href = "https://wa.me/" + link.getAttribute("data-wa") + "?text=" + encodeURIComponent(texte["wa.text"]);
    });

    document.querySelectorAll("[data-sprache]").forEach(function (knopf) {
      knopf.setAttribute("aria-pressed", String(knopf.getAttribute("data-sprache") === sprache));
    });

    try { localStorage.setItem("sprache", sprache); } catch (e) { /* egal */ }
  }

  document.querySelectorAll("[data-sprache]").forEach(function (knopf) {
    knopf.addEventListener("click", function () {
      setzeSprache(knopf.getAttribute("data-sprache"));
    });
  });

  // Handy-Menü auf- und zuklappen
  var menueKnopf = document.querySelector(".menue-knopf");
  var navi = document.getElementById("navi");
  if (menueKnopf && navi) {
    menueKnopf.addEventListener("click", function () {
      var offen = navi.classList.toggle("offen");
      menueKnopf.setAttribute("aria-expanded", String(offen));
    });
    navi.addEventListener("click", function (ereignis) {
      if (ereignis.target.tagName === "A") {
        navi.classList.remove("offen");
        menueKnopf.setAttribute("aria-expanded", "false");
      }
    });
  }

  // Formulare an senden.php schicken und das Ergebnis in der gewählten Sprache zeigen.
  // Ohne JavaScript schickt der Browser das Formular normal ab; senden.php zeigt dann eine eigene Seite.
  function zeigeHinweis(formular, schluessel) {
    var hinweis = formular.querySelector(".form-hinweis");
    hinweis.setAttribute("data-i18n", schluessel);   // damit der Hinweis beim Sprachwechsel mitwechselt
    hinweis.textContent = TEXTE[document.documentElement.lang][schluessel];
    hinweis.hidden = false;
  }

  document.querySelectorAll('form[action="senden.php"]').forEach(function (formular) {
    formular.addEventListener("submit", function (ereignis) {
      ereignis.preventDefault();
      var knopf = formular.querySelector('button[type="submit"]');
      knopf.disabled = true;
      zeigeHinweis(formular, "form.sendet");

      fetch(formular.action, { method: "POST", body: new FormData(formular), headers: { Accept: "application/json" } })
        .then(function (antwort) { return antwort.ok; }, function () { return false; })
        .then(function (ok) {
          zeigeHinweis(formular, ok ? "form.ok" : "form.fehler");
          if (ok) formular.reset();
          knopf.disabled = false;
        });
    });
  });

  setzeSprache(startSprache());
})();
