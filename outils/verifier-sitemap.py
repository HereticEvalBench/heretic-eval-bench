#!/usr/bin/env python3
"""Garde mécanique SITE-164 : hygiène du sitemap du site.

Échoue (code 1) en nommant chaque écart :
- merci.html (page post-soumission) ou 404.html dans le sitemap ;
- une entrée sans <lastmod> au format AAAA-MM-JJ valide et non futur ;
- un loc en double ;
- (arbre local seulement) un loc sans fichier correspondant dans docs/,
  ou un fichier HTML publié de docs/ absent du sitemap
  (exclusions assumées : 404.html et merci.html).
Usage : python3 outils/verifier-sitemap.py [--vivant]
--vivant revérifie le sitemap servi sur https://hereticeval.com.
"""
import datetime, pathlib, re, sys, urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent / "docs"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
EXCLUS = {"404.html", "merci.html", "study-template.html"}


def est_exclue(rel):
    """SITE-28 (25 déc. 2026) : l'exclusion de SITE-164 vaut pour le
    nom de fichier, dans toutes les langues : aucune page 404 ni
    aucune page merci, en anglais, en français ou en chinois, ne
    figure au sitemap, et aucune n'y est exigée.
    SITE-173 (25 déc. 2026) : study-template.html, gabarit de page
    d'étude en noindex, jamais une étude parue, est exclu au même
    titre, dans toutes les langues."""
    return rel.rsplit("/", 1)[-1] in EXCLUS
BASE = "https://hereticeval.com/"


def entrees(xml_bytes):
    racine = ET.fromstring(xml_bytes)
    sortie = []
    for u in racine.findall("s:url", NS):
        loc = u.find("s:loc", NS)
        lm = u.find("s:lastmod", NS)
        sortie.append((loc.text.strip() if loc is not None and loc.text else "",
                       lm.text.strip() if lm is not None and lm.text else None))
    return sortie


def controles_communs(liste):
    ecarts = []
    vus = set()
    aujourdhui = datetime.date.today().isoformat()
    for loc, lm in liste:
        rel = loc[len(BASE):] if loc.startswith(BASE) else loc
        if est_exclue(rel):
            ecarts.append(f"page exclue présente au sitemap : {rel}")
        if loc in vus:
            ecarts.append(f"loc en double : {loc}")
        vus.add(loc)
        if lm is None:
            ecarts.append(f"lastmod absent : {rel or loc}")
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", lm):
            ecarts.append(f"lastmod mal formé ({lm}) : {rel or loc}")
        else:
            try:
                datetime.date.fromisoformat(lm)
            except ValueError:
                ecarts.append(f"lastmod invalide ({lm}) : {rel or loc}")
            else:
                if lm > aujourdhui:
                    ecarts.append(f"lastmod futur ({lm}) : {rel or loc}")
    return ecarts


def verifier_arbre():
    liste = entrees((ROOT / "sitemap.xml").read_bytes())
    ecarts = controles_communs(liste)
    # SITE-28 : une URL de répertoire (/, /fr/, /zh/) désigne son
    # index.html ; elle se normalise avant les contrôles de fichiers.
    locs = {(((loc[len(BASE):] if loc.startswith(BASE) else loc) or "index.html")
             if not (loc[len(BASE):] if loc.startswith(BASE) else loc).endswith("/")
             else (loc[len(BASE):] if loc.startswith(BASE) else loc) + "index.html")
            for loc, _ in liste}
    for loc in sorted(locs):
        if not (ROOT / loc).is_file():
            ecarts.append(f"loc sans fichier publié : {loc}")
    for p in sorted(ROOT.rglob("*.html")):
        rel = str(p.relative_to(ROOT))
        if not est_exclue(rel) and rel not in locs:
            ecarts.append(f"page publiée absente du sitemap : {rel}")
    return ecarts


def verifier_vivant():
    with urllib.request.urlopen(BASE + "sitemap.xml", timeout=30) as r:
        return controles_communs(entrees(r.read()))


if __name__ == "__main__":
    ecarts = verifier_vivant() if "--vivant" in sys.argv else verifier_arbre()
    if ecarts:
        print("SITEMAP EN ÉCART :", *ecarts, sep="\n  ")
        sys.exit(1)
    print("sitemap : zéro écart")
