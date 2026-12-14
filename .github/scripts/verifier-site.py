"""Contrôle du site statique : chaque page HTML a un titre et un viewport,
ses liens et images locaux existent, et ses scripts en ligne sont du JavaScript valide."""
import pathlib, subprocess, sys, tempfile
from html.parser import HTMLParser

RACINE = pathlib.Path(__file__).resolve().parents[2]
erreurs = []

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titre = self.viewport = False
        self.liens, self.scripts = [], []
        self._dans_script = False
        self._dans_titre = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._dans_titre = True
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        for cle in ("href", "src"):
            if a.get(cle) and not (tag == "link" and a.get("rel") in ("preconnect", "dns-prefetch")):
                self.liens.append(a[cle])
        if tag == "script" and not a.get("src") and a.get("type") in (None, "", "module", "text/javascript"):
            self._dans_script = True
            self.scripts.append("")

    def handle_endtag(self, tag):
        if tag == "script":
            self._dans_script = False
        if tag == "title":
            self._dans_titre = False

    def handle_data(self, data):
        if self._dans_script:
            self.scripts[-1] += data
        if self._dans_titre and data.strip():
            self.titre = True

pages = sorted(p for p in RACINE.rglob("*.html") if ".git" not in p.parts)
for page in pages:
    nom = page.relative_to(RACINE)
    p = Page()
    p.feed(page.read_text(encoding="utf-8"))
    if not p.titre:
        erreurs.append(f"{nom} : pas de <title>")
    if not p.viewport:
        erreurs.append(f"{nom} : pas de <meta name=viewport> (mobile)")
    for lien in p.liens:
        if lien.startswith(("http:", "https:", "//", "mailto:", "tel:", "data:", "#", "javascript:")) or "{" in lien:
            continue
        chemin = lien.split("#")[0].split("?")[0]
        if not chemin:
            continue
        cible = (RACINE / chemin.lstrip("/")) if chemin.startswith("/") else (page.parent / chemin)
        if not (cible.exists() or (cible / "index.html").exists() or cible.with_suffix(".html").exists()):
            erreurs.append(f"{nom} : lien local cassé → {lien}")
    for i, js in enumerate(p.scripts, 1):
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as f:
            f.write(js)
        r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
        if r.returncode:
            erreurs.append(f"{nom} : script en ligne n°{i} invalide\n{r.stderr.strip()}")

print(f"{len(pages)} pages contrôlées")
for e in erreurs:
    print(f"::error::{e}")
sys.exit(1 if erreurs else 0)
