"""Baut die verschlüsselte Vorschau der IXA-Webseite und die Zona echipei für GitHub Pages.

Alle HTML-Seiten und alle Dateien (Plan, Excel, Präsentation, Video, Folien) werden mit dem Vorschau-Code
verschlüsselt (AES-256-GCM, Schlüssel per PBKDF2 aus dem Code). Ohne Code ist weder im Browser noch auf
GitHub etwas lesbar. Formulare senden in der Vorschau nichts (GitHub Pages kann kein PHP).

Aufruf:  python erstellen.py IXA-CODE
Danach:  git add -A && git commit -m "Vorschau aktualisiert" && git push
"""
import base64
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from openpyxl import load_workbook
from PIL import Image

QUELLE = Path(r"C:\Users\bfw\Projekte\ixa-webseite")
PLAN = Path(r"C:\Users\bfw\Desktop\IXA_sortiert\IXA_BMSB_Plan_2027_DE_RO")
ZIEL = Path(__file__).resolve().parent
SEITEN = ["index.html", "impressum.html", "datenschutz.html"]
OFFEN = ["css", "js", "bilder", "favicon.ico", "manifest.json"]   # ohne Geheimnisse, bleiben unverschlüsselt
RUNDEN = 250_000

# Dateien der Zona echipei: (Kennung, Datei im Plan-Ordner, Anzeigename, MIME-Typ)
DATEIEN = [
    ("video", "06_Prezentare/IXA_BMSB_Plan_2027_RO.mp4", "IXA_BMSB_Plan_2027_RO.mp4", "video/mp4"),
    ("pptx", "06_Prezentare/IXA_BMSB_Plan_2027_RO.pptx", "IXA_BMSB_Plan_2027_RO.pptx",
     "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    ("plan", "01_Plan_IXA_BMSB_2027_DE_RO.pdf", "Plan_IXA_BMSB_2027_DE_RO.pdf", "application/pdf"),
    ("citeste", "00_LIES_MICH_CITESTE.pdf", "Citeste_mai_intai.pdf", "application/pdf"),
    ("prognoza", "02_Prognoza_IXA_2027-2028.xlsx", "Prognoza_IXA_2027-2028.xlsx",
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("marketing", "03_Marketing_Recrutare.xlsx", "Marketing_Recrutare.xlsx",
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("bmsb", "04_BMSB_Constructii_Alpinism.xlsx", "BMSB_Constructii_Alpinism.xlsx",
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("finder", "05_Firmen-Finder/Firmen-Finder_12.12.2026_RO.xlsx", "Firmen-Finder_12.12.2026_RO.xlsx",
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("finder_ghid", "05_Firmen-Finder/Anleitung_Firmen-Finder_DE_RO.pdf", "Ghid_Firmen-Finder.pdf", "application/pdf"),
]

HINWEIS = {
    "Entwurf – Texte, Bilder und Kontaktdaten sind Platzhalter.": "Vorschau – die Formulare senden noch nichts. Bitte schreiben Sie uns per WhatsApp.",
    "Schiță – textele, imaginile și datele de contact sunt provizorii.": "Previzualizare – formularele nu trimit încă date. Scrieți-ne pe WhatsApp.",
    "Draft – texts, images and contact details are placeholders.": "Preview – the forms do not send anything yet. Please message us on WhatsApp.",
    "<span>© 2026 IXA Smart</span>": '<span>© 2026 IXA Smart · <a href="echipa.html">Zona echipei</a></span>',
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
      cod = cod.trim().toUpperCase();
      try {
        var pagina = await decripteaza(cod);
        if (salveaza) { try { localStorage.setItem(CHEIE, cod); } catch (e) {} }
        window.__ixaCod = cod;   // pentru fișierele din Zona echipei
        document.open(); document.write(pagina); document.close();
        return true;
      } catch (e) { return false; }
    }
    document.getElementById("tor").addEventListener("submit", async function (ev) {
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


def b64(daten: bytes) -> str:
    return base64.b64encode(daten).decode()


def schluessel(code: str, salz: bytes) -> bytes:
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salz, iterations=RUNDEN).derive(code.encode())


def seite_verschluesseln(text: str, code: str) -> str:
    salz, iv = os.urandom(16), os.urandom(12)
    daten = AESGCM(schluessel(code, salz)).encrypt(iv, text.encode("utf-8"), None)
    return HUELLE.replace("__DATEN__", json.dumps({"salt": b64(salz), "iv": b64(iv), "date": b64(daten), "runden": RUNDEN}))


def folien_exportieren(ordner: Path) -> list[Path]:
    """Exportiert die Folien der Präsentation als Bilder (über PowerPoint) und verkleinert sie zu JPG."""
    pptx = PLAN / "06_Prezentare" / "IXA_BMSB_Plan_2027_RO.pptx"
    skript = (f"$pp = New-Object -ComObject PowerPoint.Application; "
              f"$p = $pp.Presentations.Open('{pptx}', $true, $false, $false); "
              f"foreach ($s in $p.Slides) {{ $s.Export('{ordner}\\folie_' + $s.SlideIndex.ToString('00') + '.png', 'PNG', 1600, 900) }}; "
              f"$p.Close(); $pp.Quit()")
    subprocess.run(["powershell", "-NoProfile", "-Command", skript], check=True, capture_output=True)
    bilder = []
    for png in sorted(ordner.glob("folie_*.png")):
        jpg = png.with_suffix(".jpg")
        Image.open(png).convert("RGB").save(jpg, quality=82, optimize=True)
        bilder.append(jpg)
    return bilder


def zahlen() -> dict:
    """Kennzahlen direkt aus den Excel-Dateien des Plans (von Excel berechnete Werte)."""
    rez = load_workbook(PLAN / "02_Prognoza_IXA_2027-2028.xlsx", data_only=True)["Rezumat"]
    prognose = [[rez.cell(r, c).value for c in range(1, 10)] for r in (4, 5, 6)]
    bmsb = load_workbook(PLAN / "04_BMSB_Constructii_Alpinism.xlsx", data_only=True)
    calc = bmsb["Calcul_manopera_vs_material"]
    vergleich = {zeile: (calc[f"E{zeile}"].value, calc[f"F{zeile}"].value) for zeile in (5, 9, 11)}
    pipe = bmsb["Pipeline_proiecte"]
    licitatii = []
    for zeile in pipe.iter_rows(min_row=4):
        if zeile[2].value == "Licitație publică":
            link = zeile[11].hyperlink.target if zeile[11].hyperlink else ""
            datum = str(zeile[5].value or "")
            datum = ".".join(reversed(datum[:10].split("-"))) if len(datum) >= 10 and datum[4] == "-" else datum
            licitatii.append([datum, zeile[0].value, zeile[1].value, zeile[4].value, zeile[3].value, link])
    alp = bmsb["Alpinism_utilitar"]
    werte = {alp.cell(r, 1).value: alp.cell(r, 4).value for r in range(1, alp.max_row + 1) if alp.cell(r, 1).value}
    return {"prognose": prognose, "vergleich": vergleich, "licitatii": licitatii,
            "alp_venit": werte["Venit pe lună"], "alp_profit": werte["Profit pe lună"]}


def euro(wert: float) -> str:
    return f"{wert:,.0f} €".replace(",", ".")


def echipa_seite(dateien: dict, folien: list[dict], z: dict) -> str:
    e = html.escape
    knopf = lambda kennung, text: f'<button class="knopf knopf--klein" type="button" data-fisier="{kennung}">{e(text)}</button>'
    prognose = "".join(
        f"<tr><td><strong>{e(str(p[0]))}</strong></td><td>{p[1]}</td><td>{euro(p[3])}</td><td>{euro(p[4])}</td><td>{p[5]}</td><td>{euro(p[7])}</td><td>{e(str(p[8]))}</td></tr>"
        for p in z["prognose"])
    v = z["vergleich"]
    licitatii = "".join(
        f"<tr><td class=\"eng\">{e(str(l[0]))}</td><td>{e(str(l[1]))}</td><td>{e(str(l[2]))}</td><td>{e(str(l[3]))}</td><td>{e(str(l[4]))}</td>"
        f"<td>{f'<a href=\"{e(l[5])}\" target=\"_blank\" rel=\"noopener\">deschide</a>' if l[5] else ''}</td></tr>"
        for l in z["licitatii"])
    galerie = "".join(f'<figure><img data-folie="{f["id"]}" alt="Slide {i + 1}"><figcaption>Slide {i + 1}</figcaption></figure>'
                      for i, f in enumerate(folien))
    meta = json.dumps({"fisiere": dateien, "folii": folien})
    return f"""<!DOCTYPE html>
<html lang="ro">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>Zona echipei – IXA Smart & BMSB</title>
  <link rel="icon" href="favicon.ico" sizes="48x48">
  <link rel="stylesheet" href="css/style.css">
  <style>
    .zona h2 {{ margin: 40px 0 12px; font-family: var(--schrift-titel); font-size: 1.6rem; text-transform: uppercase; }}
    .zona h2::before {{ content: ""; display: block; width: 48px; height: 6px; margin-bottom: 12px; background: var(--signal); }}
    .zona p {{ margin-bottom: 10px; max-width: 60em; }}
    .randuri {{ display: grid; gap: 10px; }}
    .rand {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 14px 16px; background: var(--flaeche); border: 1px solid var(--linie); border-radius: 6px; }}
    .rand span {{ color: var(--grau); font-size: .92rem; }}
    .video-cutie {{ background: #000; border-radius: 6px; overflow: hidden; aspect-ratio: 16 / 9; display: grid; place-items: center; }}
    .video-cutie video {{ width: 100%; height: 100%; }}
    .galerie {{ display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); }}
    .galerie img {{ width: 100%; aspect-ratio: 16 / 9; background: var(--linie); border-radius: 4px; cursor: zoom-in; }}
    .galerie figcaption {{ font-size: .85rem; color: var(--grau); }}
    .cifre {{ display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); margin: 12px 0; }}
    .cifra {{ background: var(--tinte); color: #fff; padding: 18px; border-radius: 6px; }}
    .cifra strong {{ display: block; color: var(--signal); font-family: var(--schrift-titel); font-size: 1.8rem; }}
    .stare {{ font-size: .9rem; color: var(--grau); }}
    .meniu {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 16px 0 8px; }}
    .meniu a {{ padding: 6px 12px; border: 1px solid var(--tinte); border-radius: 4px; text-decoration: none; font-weight: 600; font-size: .92rem; }}
  </style>
</head>
<body>
  <header class="kopf"><div class="rahmen kopf__innen">
    <a class="logo" href="index.html"><img src="bilder/logo-ixa.svg" alt="IXA Smart" width="240" height="100"></a>
    <a class="knopf knopf--klein knopf--hell" href="index.html">← Site-ul</a>
  </div></header>
  <main class="abschnitt zona"><div class="rahmen">
    <p class="start__oben" style="color:var(--signal)">Intern – doar pentru echipă</p>
    <h1 class="titel">Zona echipei – Planul 2027–2028</h1>
    <p>Aici găsiți tot ce am pregătit: videoul, prezentarea, diagramele, planul complet, fișierele Excel și rubrica BMSB.
       Toate fișierele sunt criptate cu codul vostru și se deschid doar aici. Nu trimiteți linkul și codul mai departe.</p>
    <nav class="meniu">
      <a href="#video">Video</a><a href="#prezentare">Prezentare și diagrame</a><a href="#plan">Planul</a>
      <a href="#excel">Excel</a><a href="#bmsb">BMSB</a><a href="#alpinism">Alpinism utilitar</a>
    </nav>

    <h2 id="video">Video – planul în 9 minute</h2>
    <div class="video-cutie" id="video-cutie">{knopf("video", "▶ Pornește videoul (15 MB)")}</div>
    <p class="stare" data-stare="video"></p>

    <h2 id="prezentare">Prezentarea și diagramele</h2>
    <div class="randuri">
      <div class="rand"><div><strong>Prezentarea PowerPoint</strong><br><span>17 slide-uri, cu note pentru vorbitor</span></div>{knopf("pptx", "Descarcă")}</div>
    </div>
    <p class="stare">Toate slide-urile (apăsați pe o imagine ca să o vedeți mare):</p>
    <div class="galerie">{galerie}</div>

    <h2 id="plan">Planul complet</h2>
    <div class="randuri">
      <div class="rand"><div><strong>Planul IXA + BMSB 2027–2028</strong><br><span>PDF, 12 pagini, germană și română – capitolul 0 este rezumatul</span></div>{knopf("plan", "Deschide")}</div>
      <div class="rand"><div><strong>Citește mai întâi</strong><br><span>Instrucțiuni scurte pentru dosar</span></div>{knopf("citeste", "Deschide")}</div>
    </div>

    <h2 id="excel">Fișierele Excel (în română)</h2>
    <p>Modificați doar câmpurile verzi – restul calculează Excel. Câmpurile galbene sunt estimări.</p>
    <div class="tabelle-rahmen"><table class="tabelle">
      <thead><tr><th>Scenariu</th><th>Oameni 12/2027</th><th>Venit 2027</th><th>Rezultat 2027</th><th>Oameni 12/2028</th><th>Rezultat 2028</th><th>Trecerea la DE</th></tr></thead>
      <tbody>{prognose}</tbody></table></div>
    <p class="stare">Atenție: de la 10 oameni cu asigurări germane, marja pe om scade de la aprox. 1.516 € la 647 € pe lună – clienții noi au nevoie de prețuri mai mari.</p>
    <div class="randuri">
      <div class="rand"><div><strong>Prognoza IXA 2027–2028</strong><br><span>3 scenarii, lună de lună, grafice</span></div>{knopf("prognoza", "Descarcă")}</div>
      <div class="rand"><div><strong>Marketing și recrutare</strong><br><span>Canale, plan săptămânal, texte gata de copiat, KPI, buget</span></div>{knopf("marketing", "Descarcă")}</div>
      <div class="rand"><div><strong>Firmen-Finder – firme și oameni</strong><br><span>Firme din Germania (cu telefon) și România, licitații, profiluri de candidați</span></div>{knopf("finder", "Descarcă")}</div>
      <div class="rand"><div><strong>Ghid Firmen-Finder</strong><br><span>Cum citiți fișierul</span></div>{knopf("finder_ghid", "Deschide")}</div>
    </div>

    <h2 id="bmsb">BMSB – construcții</h2>
    <p>Azi BMSB lucrează doar cu manoperă pentru Max Bögl, Leonhard Weiss și Hochtief. Banii sunt în lucrarea completă cu material
       (cornișe de pod, armături, reparații de beton). Exemplu de calcul (cifre estimative):</p>
    <div class="cifre">
      <div class="cifra"><strong>{euro(v[9][0])}</strong>profit doar cu manoperă</div>
      <div class="cifra"><strong>{euro(v[9][1])}</strong>profit ca lucrare cu material</div>
      <div class="cifra"><strong>{euro(v[11][1])}</strong>bani avansați (vârf) cu material</div>
    </div>
    <p><strong>Pașii:</strong> ofertă cu material la un antreprenor general · contracte cu furnizorii (oțel, beton, cofraje) ·
       linie de scrisori de garanție · șef de șantier vorbitor de germană · acte (PQ-VOB, SOKA-BAU, BG BAU, SIVV, SCC) ·
       licitații publice · asociere cu o firmă germană medie.</p>
    <div class="randuri">
      <div class="rand"><div><strong>BMSB – construcții și alpinism</strong><br><span>Calcul manoperă vs. material, pipeline, alpinism, documente necesare</span></div>{knopf("bmsb", "Descarcă")}</div>
    </div>
    <p class="stare">Licitații publice reale pentru poduri și construcții inginerești (din Firmen-Finder, 12.12.2026; titlurile rămân în germană):</p>
    <div class="tabelle-rahmen"><table class="tabelle">
      <thead><tr><th>Termen</th><th>Lucrare</th><th>Beneficiar</th><th>Loc</th><th>Tip</th><th>Documentație</th></tr></thead>
      <tbody>{licitatii}</tbody></table></div>

    <h2 id="alpinism">BMSB – alpinism utilitar</h2>
    <p>Ideea de la început a BMSB: reparații la poduri fără schelă, eoliene, fațade, consolidarea versanților, silozuri.
       Certificatele străine nu sunt recunoscute automat în Germania – instruim oamenii după regula germană, mereu minimum 2 pe frânghie.</p>
    <div class="cifre">
      <div class="cifra"><strong>{euro(z["alp_venit"])}</strong>venit pe lună, echipă de 4 (estimare)</div>
      <div class="cifra"><strong>{euro(z["alp_profit"])}</strong>profit pe lună (estimare)</div>
    </div>
  </div></main>
  <footer class="fuss"><div class="rahmen fuss__innen"><span>© 2026 IXA Smart · BMSB · intern</span></div></footer>
  <script>
  (function () {{
    var META = {meta};
    var cheiePromisa = null;
    function b64(t) {{ return Uint8Array.from(atob(t), function (c) {{ return c.charCodeAt(0); }}); }}
    function cod() {{
      if (window.__ixaCod) return window.__ixaCod;
      try {{ return localStorage.getItem("ixa_vorschau_cod") || ""; }} catch (e) {{ return ""; }}
    }}
    function cheie() {{
      if (!cheiePromisa) {{
        cheiePromisa = crypto.subtle.importKey("raw", new TextEncoder().encode(cod()), "PBKDF2", false, ["deriveKey"]).then(function (baza) {{
          return crypto.subtle.deriveKey({{ name: "PBKDF2", salt: b64(META.fisiere.salt), iterations: {RUNDEN}, hash: "SHA-256" }},
            baza, {{ name: "AES-GCM", length: 256 }}, false, ["decrypt"]);
        }});
      }}
      return cheiePromisa;
    }}
    async function deschide(info) {{
      var raspuns = await fetch(info.f);
      if (!raspuns.ok) throw new Error("fișier lipsă");
      var date = await crypto.subtle.decrypt({{ name: "AES-GCM", iv: b64(info.iv) }}, await cheie(), await raspuns.arrayBuffer());
      return URL.createObjectURL(new Blob([date], {{ type: info.mime }}));
    }}
    document.querySelectorAll("[data-fisier]").forEach(function (buton) {{
      buton.addEventListener("click", async function () {{
        var id = buton.getAttribute("data-fisier"), info = META.fisiere.lista[id];
        var text = buton.textContent;
        buton.disabled = true; buton.textContent = "Se încarcă …";
        try {{
          var url = await deschide(info);
          if (id === "video") {{
            var v = document.createElement("video");
            v.controls = true; v.src = url; v.setAttribute("playsinline", "");
            var cutie = document.getElementById("video-cutie"); cutie.innerHTML = ""; cutie.appendChild(v); v.play();
            return;
          }}
          var a = document.createElement("a");
          a.href = url;
          if (info.mime === "application/pdf") {{ a.target = "_blank"; a.rel = "noopener"; }} else {{ a.download = info.nume; }}
          document.body.appendChild(a); a.click(); a.remove();
          buton.textContent = text;
        }} catch (e) {{
          buton.textContent = "Eroare – reîncărcați pagina";
        }} finally {{ buton.disabled = false; }}
      }});
    }});
    (async function () {{
      for (var i = 0; i < META.folii.length; i++) {{
        var img = document.querySelector('[data-folie="' + META.folii[i].id + '"]');
        try {{ img.src = await deschide(META.folii[i]); img.onclick = function () {{ window.open(this.src, "_blank"); }}; }} catch (e) {{}}
      }}
    }})();
  }})();
  </script>
</body>
</html>
"""


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Aufruf: python erstellen.py IXA-CODE")
    code = sys.argv[1].strip().upper()

    # Offene Dateien der Webseite (ohne Geheimnisse)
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

    # Verschlüsselte Dateien der Zona echipei – ein Schlüssel, eigener IV je Datei, neutrale Dateinamen
    fisiere = ZIEL / "fisiere"
    if fisiere.exists():
        shutil.rmtree(fisiere)
    fisiere.mkdir()
    salz = os.urandom(16)
    aes = AESGCM(schluessel(code, salz))
    zaehler = iter(range(1, 1000))

    def ablegen(inhalt: bytes, mime: str, nume: str) -> dict:
        iv = os.urandom(12)
        datei = f"fisiere/f{next(zaehler):03d}.bin"
        (ZIEL / datei).write_bytes(aes.encrypt(iv, inhalt, None))
        return {"f": datei, "iv": b64(iv), "mime": mime, "nume": nume}

    liste = {kennung: ablegen((PLAN / pfad).read_bytes(), mime, nume) for kennung, pfad, nume, mime in DATEIEN}
    with tempfile.TemporaryDirectory() as tmp:
        folien = [dict(ablegen(jpg.read_bytes(), "image/jpeg", jpg.name), id=f"s{i + 1:02d}")
                  for i, jpg in enumerate(folien_exportieren(Path(tmp)))]

    # Verschlüsselte HTML-Seiten
    for seite in SEITEN:
        html_text = (QUELLE / seite).read_text(encoding="utf-8")
        for alt, neu in HINWEIS.items():
            html_text = html_text.replace(alt, neu)
        (ZIEL / seite).write_text(seite_verschluesseln(html_text, code), encoding="utf-8")
    echipa = echipa_seite({"salt": b64(salz), "lista": liste}, folien, zahlen())
    (ZIEL / "echipa.html").write_text(seite_verschluesseln(echipa, code), encoding="utf-8")
    (ZIEL / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Vorschau gebaut: {len(SEITEN) + 1} Seiten, {len(liste)} Dateien, {len(folien)} Folien")


if __name__ == "__main__":
    main()
