"""Baut die verschlüsselte Vorschau der IXA-Webseite für GitHub Pages.

Die HTML-Seiten werden mit dem Vorschau-Code verschlüsselt (AES-256-GCM, Schlüssel per PBKDF2 aus dem Code).
Ohne Code ist der Inhalt weder im Browser noch auf GitHub lesbar. Formulare senden in der Vorschau nichts
(GitHub Pages kann kein PHP) – Besucher werden auf WhatsApp verwiesen.

Aufruf:  python erstellen.py IXA-CODE
Danach:  git add -A && git commit -m "Vorschau aktualisiert" && git push
"""
import base64
import json
import os
import shutil
import sys
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

QUELLE = Path(r"C:\Users\bfw\Projekte\ixa-webseite")
ZIEL = Path(__file__).resolve().parent
SEITEN = ["index.html", "impressum.html", "datenschutz.html"]
OFFEN = ["css", "js", "bilder", "favicon.ico", "manifest.json"]   # ohne Geheimnisse, bleiben unverschlüsselt
RUNDEN = 250_000

HINWEIS = {
    "Entwurf – Texte, Bilder und Kontaktdaten sind Platzhalter.": "Vorschau – die Formulare senden noch nichts. Bitte schreiben Sie uns per WhatsApp.",
    "Schiță – textele, imaginile și datele de contact sunt provizorii.": "Previzualizare – formularele nu trimit încă date. Scrieți-ne pe WhatsApp.",
    "Draft – texts, images and contact details are placeholders.": "Preview – the forms do not send anything yet. Please message us on WhatsApp.",
}

HUELLE = """<!DOCTYPE html>
<html lang="ro">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>IXA Smart – Previzualizare / Vorschau</title>
  <link rel="icon" href="favicon.ico" sizes="48x48">
  <link rel="stylesheet" href="css/style.css">
</head>
<body>
  <main class="abschnitt">
    <div class="rahmen">
      <img src="bilder/logo-ixa.svg" alt="IXA Smart" width="240" height="100">
      <form class="karte formular anmeldung vorschau" id="tor">
        <h3>Previzualizare / Vorschau</h3>
        <p>Site-ul nu este încă public. Introduceți codul primit de la IXA.<br>
           <span class="hinweis">Die Webseite ist noch nicht öffentlich. Bitte den Code von IXA eingeben.</span></p>
        <div class="feld">
          <label for="cod">Cod / Code</label>
          <input id="cod" type="text" autocomplete="off" autocapitalize="characters" required autofocus>
        </div>
        <button class="knopf" type="submit">Intră / Weiter</button>
        <p class="form-hinweis" id="mesaj" role="alert" hidden></p>
      </form>
    </div>
  </main>
  <script>
  (function () {
    var DATE = __DATEN__;
    var CHEIE = "ixa_vorschau_cod";
    function b64(t) { return Uint8Array.from(atob(t), function (c) { return c.charCodeAt(0); }); }
    async function decripteaza(cod) {
      var baza = await crypto.subtle.importKey("raw", new TextEncoder().encode(cod), "PBKDF2", false, ["deriveKey"]);
      var cheie = await crypto.subtle.deriveKey({ name: "PBKDF2", salt: b64(DATE.salt), iterations: DATE.runden, hash: "SHA-256" },
        baza, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
      var text = await crypto.subtle.decrypt({ name: "AES-GCM", iv: b64(DATE.iv) }, cheie, b64(DATE.date));
      return new TextDecoder().decode(text);
    }
    async function incearca(cod, salveaza) {
      try {
        var pagina = await decripteaza(cod.trim().toUpperCase());
        if (salveaza) { try { localStorage.setItem(CHEIE, cod.trim().toUpperCase()); } catch (e) {} }
        document.open(); document.write(pagina); document.close();
        return true;
      } catch (e) { return false; }
    }
    var tor = document.getElementById("tor");
    tor.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      var mesaj = document.getElementById("mesaj");
      mesaj.hidden = true;
      if (!(await incearca(document.getElementById("cod").value, true))) {
        mesaj.textContent = "Cod greșit / Code falsch."; mesaj.hidden = false;
      }
    });
    var salvat = null;
    try { salvat = localStorage.getItem(CHEIE); } catch (e) {}
    if (salvat) { incearca(salvat, false); }
  })();
  </script>
</body>
</html>
"""


def verschluesseln(text: str, code: str) -> dict:
    salz, iv = os.urandom(16), os.urandom(12)
    schluessel = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salz, iterations=RUNDEN).derive(code.encode())
    daten = AESGCM(schluessel).encrypt(iv, text.encode("utf-8"), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"salt": b(salz), "iv": b(iv), "date": b(daten), "runden": RUNDEN}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Aufruf: python erstellen.py IXA-CODE")
    code = sys.argv[1].strip().upper()
    for name in OFFEN:
        quelle, ziel = QUELLE / name, ZIEL / name
        if ziel.is_dir():
            shutil.rmtree(ziel)
        (shutil.copytree if quelle.is_dir() else shutil.copy2)(quelle, ziel)
    sprachen = ZIEL / "js" / "sprachen.js"
    text = sprachen.read_text(encoding="utf-8")
    for alt, neu in HINWEIS.items():
        text = text.replace(alt, neu)
    sprachen.write_text(text, encoding="utf-8")
    for seite in SEITEN:
        html = (QUELLE / seite).read_text(encoding="utf-8")
        for alt, neu in HINWEIS.items():
            html = html.replace(alt, neu)
        huelle = HUELLE.replace("__DATEN__", json.dumps(verschluesseln(html, code)))
        (ZIEL / seite).write_text(huelle, encoding="utf-8")
    (ZIEL / ".nojekyll").write_text("", encoding="utf-8")
    print("Vorschau gebaut:", ", ".join(SEITEN))


if __name__ == "__main__":
    main()
