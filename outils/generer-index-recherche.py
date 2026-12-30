#!/usr/bin/env python3
"""SITE-228 : genere l'index de recherche plein texte statique du site.

Pour chaque langue (EN a la racine de docs/, FR dans docs/fr/, ZH dans
docs/zh/), lit les pages HTML publiques, en extrait le contenu principal
(hors navigation, en-tete, pied, scripts), le decoupe en sections par
titre (h1, h2, h3) en gardant l'ancre de la section, et ecrit un index
JSON statique interroge dans le navigateur du visiteur par
assets/search.js : aucun serveur de recherche, aucune requete a un
tiers, compatible avec la promesse sans traceur du site.

Perimetre (correctif de SITE-228) : tout le contenu public, explorateurs
exclus (explorer-*.html, pages de donnees par rapport), pages de
redirection (report-019.html, report-020.html, alias des rapports de
quantification), 404, page de remerciement et gabarit d'etude exclus.

Sorties : docs/search-index.json, docs/fr/search-index.json,
docs/zh/search-index.json. A regenerer a chaque publication (porte de
publication, etape 1quater de plateforme/ETAT-BRANCHEMENT.md).
"""
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOCS = RACINE / "docs"
EXCLUS_NOMS = {"404.html", "merci.html", "search.html", "study-template.html",
               "report-019.html", "report-020.html"}
MAX_TEXTE_SECTION = 1800
MIN_TEXTE_SECTION = 30


def nom_exclu(nom):
    return nom in EXCLUS_NOMS or nom.startswith("explorer-")


class Extracteur(HTMLParser):
    """Extrait titre de page et sections (titre + ancre + texte)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titre_page = ""
        self.sections = []          # {h, a, x}
        self._skip = 0              # profondeur header/footer/nav/script/style
        self._dans_main = False
        self._main_vu = False
        self._dans_titre = False
        self._titre_courant = None  # texte du titre en cours de lecture
        self._ancre_titre = ""
        self._ancre_vue = ""        # dernier id vu sur un conteneur
        self._texte = []            # morceaux de la section courante
        self._titre_section = ""
        self._ancre_section = ""

    def _flush(self):
        texte = re.sub(r"\s+", " ", " ".join(self._texte)).strip()
        if self._titre_section and len(texte) >= MIN_TEXTE_SECTION:
            # Tronquer sur une frontiere de mot : jamais au milieu d'un
            # mot (un DOI coupe en deux deviendrait un faux DOI cite).
            coupe = texte[:MAX_TEXTE_SECTION]
            if len(texte) > MAX_TEXTE_SECTION:
                coupe = coupe.rsplit(" ", 1)[0]
            self.sections.append({
                "h": self._titre_section[:160],
                "a": self._ancre_section,
                "x": coupe,
            })
        self._texte = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("header", "footer", "nav", "script", "style", "noscript"):
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "main":
            self._dans_main = True
            self._main_vu = True
            return
        if tag == "title":
            self._dans_titre = True
            return
        if not (self._dans_main or not self._main_vu):
            return
        if tag in ("section", "article", "div") and attrs.get("id"):
            self._ancre_vue = attrs["id"]
        if tag in ("h1", "h2", "h3"):
            self._flush()
            self._titre_courant = []
            self._ancre_titre = attrs.get("id") or self._ancre_vue
        elif tag in ("p", "li", "td", "th", "blockquote", "figcaption", "dd", "dt"):
            self._texte.append(" ")

    def handle_endtag(self, tag):
        if tag in ("header", "footer", "nav", "script", "style", "noscript"):
            if self._skip:
                self._skip -= 1
            return
        if self._skip:
            return
        if tag == "main":
            self._dans_main = False
            self._flush()
            return
        if tag == "title":
            self._dans_titre = False
            return
        if tag in ("h1", "h2", "h3") and self._titre_courant is not None:
            self._titre_section = re.sub(r"\s+", " ", " ".join(self._titre_courant)).strip()
            self._ancre_section = self._ancre_titre
            self._titre_courant = None

    def handle_data(self, data):
        if self._skip:
            return
        if self._dans_titre:
            self.titre_page += data
            return
        if self._titre_courant is not None:
            self._titre_courant.append(data)
            return
        if self._dans_main or not self._main_vu:
            # Sans <main> (pages anciennes), tout le corps hors
            # en-tete/pied compte ; avec <main>, seulement son contenu.
            if self._dans_main:
                self._texte.append(data)

    def terminer(self):
        self._flush()


def indexer_langue(dossier, langue):
    entrees = []
    pages = 0
    for fichier in sorted(dossier.glob("*.html")):
        if nom_exclu(fichier.name):
            continue
        html = fichier.read_text(encoding="utf-8", errors="replace")
        if 'http-equiv="refresh"' in html[:3000]:
            continue  # page de redirection
        ex = Extracteur()
        ex.feed(html)
        ex.terminer()
        titre = re.sub(r"\s+", " ", ex.titre_page).strip()
        titre = re.sub(r"\s*\|\s*Heretic Eval Bench\s*$", "", titre)
        if not ex.sections:
            continue
        pages += 1
        for s in ex.sections:
            entrees.append({"u": fichier.name, "a": s["a"], "t": titre,
                            "h": s["h"], "x": s["x"]})
    index = {"lang": langue, "generated": "2026-12-30", "pages": pages,
             "sections": len(entrees), "entries": entrees}
    sortie = dossier / "search-index.json"
    sortie.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")),
                      encoding="utf-8")
    print(f"{langue}: {pages} pages, {len(entrees)} sections, "
          f"{sortie.stat().st_size} octets -> {sortie.relative_to(RACINE)}")
    return index


def main():
    indexer_langue(DOCS, "en")
    indexer_langue(DOCS / "fr", "fr")
    indexer_langue(DOCS / "zh", "zh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
