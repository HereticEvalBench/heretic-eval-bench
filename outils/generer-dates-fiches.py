#!/usr/bin/env python3
"""SITE-283, point 5, volet fiches modeles : lignes de controle sous regle.

Source unique des lignes de controle en amont (« upstream check ») des
fiches modeles : outils/dates-fiches-modeles.json (une entree par fiche,
une ligne par <li> de controle de la fiche, contenu HTML exact du <li>
dans chaque langue, date ISO de la ligne). Le present script reecrit
chaque <li> de controle depuis cette source et controle, dans les
trois langues :

- couverture : chaque fiche docs/model-*.html a une entree de la source,
  chaque entree de la source correspond a une fiche servie, et le nombre
  de <li> de controle de chaque fiche egale le nombre de lignes de son
  entree ;
- coherence des dates : la date ISO portee par une ligne est identique
  dans les trois langues (une date changee dans une seule langue est
  un ecart), dans la source comme dans les pages ;
- ligne servie : le contenu de chaque <li> de controle est exactement
  le texte de la source pour la langue de la page.

Les autres dates des fiches (date de la mesure, date de lecture de la
licence) sont des faits historiques du run, hors perimetre : elles ne
sont ni lues ni touchees.

Usage :
  python3 outils/generer-dates-fiches.py            # regenere les lignes
  python3 outils/generer-dates-fiches.py --verifier # ne modifie rien, ecarts en sortie 1
"""
import json, pathlib, re, sys

RACINE = pathlib.Path(__file__).resolve().parent.parent
SOURCE = RACINE / "outils" / "dates-fiches-modeles.json"
DOSSIERS = {
    "en": RACINE / "docs",
    "fr": RACINE / "docs" / "fr",
    "zh": RACINE / "docs" / "zh",
}
MARQUEURS = {"en": r"upstream check", "fr": r"vérification en amont", "zh": r"上游核查"}
DATE_ISO = re.compile(r"20\d\d-\d\d-\d\d")


def charger():
    return json.loads(SOURCE.read_text(encoding="utf-8"))["entrees"]


def controles_source(entrees):
    ecarts = []
    vus = set()
    for e in entrees:
        if e["fiche"] in vus:
            ecarts.append(f"fiche en double dans la source : {e['fiche']}")
        vus.add(e["fiche"])
        for i, ligne in enumerate(e["lignes"]):
            for lang in ("en", "fr", "zh"):
                texte = ligne["textes"].get(lang, "")
                if not texte:
                    ecarts.append(f"{e['fiche']} ligne {i} : texte {lang} absent")
                    continue
                d = DATE_ISO.search(re.sub(r"<[^>]+>", "", texte))
                if not d:
                    ecarts.append(f"{e['fiche']} ligne {i} : texte {lang} sans date ISO")
                elif d.group(0) != ligne["date"]:
                    ecarts.append(
                        f"{e['fiche']} ligne {i} : date du texte {lang} {d.group(0)} "
                        f"!= date de la ligne {ligne['date']}")
    return ecarts


def lignes_controle(texte, lang):
    """Rend (debut, fin, contenu) de chaque <li> de controle, dans l'ordre."""
    sorties = []
    for m in re.finditer(r"<li>(.*?)</li>", texte, re.S):
        plain = re.sub(r"<[^>]+>", "", m.group(1))
        if re.search(MARQUEURS[lang], plain, re.I):
            sorties.append((m.start(1), m.end(1), m.group(1)))
    return sorties


def traiter(entrees, lang, appliquer):
    par_fiche = {e["fiche"]: e for e in entrees}
    ecarts = []
    dossier = DOSSIERS[lang]
    fiches_servies = sorted(p.name for p in dossier.glob("model-*.html"))
    for fiche in fiches_servies:
        if fiche not in par_fiche:
            ecarts.append(f"{lang} : fiche sans entree dans la source : {fiche}")
    for fiche in par_fiche:
        if fiche not in fiches_servies:
            ecarts.append(f"{lang} : entree de la source sans fiche servie : {fiche}")
    for fiche in fiches_servies:
        entree = par_fiche.get(fiche)
        if entree is None:
            continue
        page = dossier / fiche
        texte = page.read_text(encoding="utf-8")
        trouvees = lignes_controle(texte, lang)
        attendues = entree["lignes"]
        if len(trouvees) != len(attendues):
            ecarts.append(
                f"{lang} : {fiche} : {len(trouvees)} ligne(s) de controle servie(s) "
                f"contre {len(attendues)} dans la source")
            continue
        remplacements = []
        for i, ((debut, fin, contenu), ligne) in enumerate(zip(trouvees, attendues)):
            attendu = ligne["textes"][lang]
            if contenu != attendu:
                ecarts.append(f"{lang} : {fiche} ligne {i} : contenu servi != source")
                remplacements.append((debut, fin, attendu))
        if appliquer and remplacements:
            morceaux = []
            pos = 0
            for debut, fin, attendu in sorted(remplacements):
                morceaux.append(texte[pos:debut])
                morceaux.append(attendu)
                pos = fin
            morceaux.append(texte[pos:])
            page.write_text("".join(morceaux), encoding="utf-8")
            print(f"{lang} : {fiche} : lignes regenerees depuis la source")
    return ecarts


def main():
    verifier = "--verifier" in sys.argv
    entrees = charger()
    ecarts = controles_source(entrees)
    for lang in ("en", "fr", "zh"):
        ecarts.extend(traiter(entrees, lang, appliquer=not verifier))
    if ecarts:
        print(f"{len(ecarts)} ecart(s) :")
        for e in ecarts:
            print(" -", e)
        return 1
    print("0 ecart : lignes de controle des fiches conformes a la source unique")
    return 0


if __name__ == "__main__":
    sys.exit(main())
