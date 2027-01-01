#!/usr/bin/env python3
"""SITE-283, point 5, volet Landscape : dates de verification sous regle.

Source unique des dates de verification des lignes des tableaux comparatifs
de la page Landscape : outils/dates-landscape.json (une entree par ligne,
cle par les liens de la ligne, contenu exact de la derniere cellule dans
chaque langue). Le present script reecrit la derniere cellule de chaque
ligne depuis cette source et controle, dans les trois langues :

- couverture : chaque ligne des tableaux comparatifs de chaque page a une
  entree de la source, et chaque entree de la source est utilisee exactement
  une fois par langue ;
- coherence des dates : l'ensemble des dates ISO portees par les trois
  textes d'une entree est identique d'une langue a l'autre (une date
  changee dans une seule langue est un ecart) ;
- cellule servie : la derniere cellule de chaque ligne est exactement le
  texte de la source pour la langue de la page.

Usage :
  python3 outils/generer-dates-landscape.py            # regenere les cellules
  python3 outils/generer-dates-landscape.py --verifier # ne modifie rien, ecarts en sortie 1
"""
import json, pathlib, re, sys

RACINE = pathlib.Path(__file__).resolve().parent.parent
SOURCE = RACINE / "outils" / "dates-landscape.json"
PAGES = {
    "en": RACINE / "docs" / "landscape.html",
    "fr": RACINE / "docs" / "fr" / "landscape.html",
    "zh": RACINE / "docs" / "zh" / "landscape.html",
}
DATE_ISO = re.compile(r"20\d\d-\d\d-\d\d")


def charger():
    source = json.loads(SOURCE.read_text())
    return source["entrees"]


def controles_source(entrees):
    ecarts = []
    vus = set()
    for e in entrees:
        if e["id"] in vus:
            ecarts.append(f"id en double dans la source : {e['id']}")
        vus.add(e["id"])
        ensembles = []
        for lang in ("en", "fr", "zh"):
            texte = e["textes"].get(lang, "")
            if not texte:
                ecarts.append(f"{e['id']} : texte {lang} absent de la source")
            if not DATE_ISO.search(texte):
                ecarts.append(f"{e['id']} : texte {lang} sans date ISO : {texte!r}")
            ensembles.append(tuple(sorted(set(DATE_ISO.findall(texte)))))
        if not (ensembles[0] == ensembles[1] == ensembles[2]):
            ecarts.append(
                f"{e['id']} : dates incoherentes entre langues : {ensembles}")
    return ecarts


def lignes_tableaux(texte_page):
    """Rend (debut, fin, href, derniere_cellule_texte) pour chaque ligne de
    donnees des tableaux de la page, dans l'ordre du document."""
    sorties = []
    for mtab in re.finditer(r"<table.*?</table>", texte_page, re.S):
        for mtr in re.finditer(r"<tr>(.*?)</tr>", mtab.group(0), re.S):
            corps = mtr.group(1)
            cellules = list(re.finditer(r"<td[^>]*>(.*?)</td>", corps, re.S))
            if not cellules:
                continue
            mhref = re.search(r'href="([^"]+)"', corps)
            if not mhref:
                continue
            derniere = cellules[-1]
            texte_cellule = re.sub(r"<[^>]+>", "", derniere.group(1)).strip()
            debut = mtab.start() + mtr.start(1) + derniere.start(1)
            fin = mtab.start() + mtr.start(1) + derniere.end(1)
            sorties.append((debut, fin, mhref.group(1), texte_cellule))
    return sorties


def traiter(entrees, lang, texte_page, appliquer):
    par_lien = {}
    for e in entrees:
        for lien in e["liens"]:
            par_lien.setdefault(lien, []).append(e)
    ecarts = []
    utilisees = {}
    remplacements = []
    for debut, fin, href, cellule in lignes_tableaux(texte_page):
        candidates = par_lien.get(href, [])
        entree = None
        for c in candidates:
            if c["id"] not in utilisees:
                entree = c
                break
        if entree is None:
            ecarts.append(f"{lang} : ligne sans entree libre dans la source : {href}")
            continue
        utilisees[entree["id"]] = utilisees.get(entree["id"], 0) + 1
        attendu = entree["textes"][lang]
        if cellule != attendu:
            ecarts.append(
                f"{lang} : {entree['id']} : cellule {cellule!r} != source {attendu!r}")
            remplacements.append((debut, fin, attendu))
    for e in entrees:
        if e["id"] not in utilisees:
            ecarts.append(f"{lang} : entree de la source absente de la page : {e['id']}")
    if appliquer and remplacements:
        morceaux = []
        pos = 0
        for debut, fin, attendu in sorted(remplacements):
            morceaux.append(texte_page[pos:debut])
            morceaux.append(attendu)
            pos = fin
        morceaux.append(texte_page[pos:])
        texte_page = "".join(morceaux)
    return ecarts, texte_page


def main():
    verifier = "--verifier" in sys.argv
    entrees = charger()
    ecarts = controles_source(entrees)
    for lang, page in PAGES.items():
        texte = page.read_text()
        e2, nouveau = traiter(entrees, lang, texte, appliquer=not verifier)
        ecarts.extend(e2)
        if not verifier and nouveau != texte:
            page.write_text(nouveau)
            print(f"{lang} : cellules regenerees depuis la source")
    if ecarts:
        print(f"{len(ecarts)} ecart(s) :")
        for e in ecarts:
            print(" -", e)
        return 1
    print("0 ecart : dates Landscape conformes a la source unique")
    return 0


if __name__ == "__main__":
    sys.exit(main())
