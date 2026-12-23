# -*- coding: utf-8 -*-
"""
test_selection.py : tests hors GPU de la règle selection-v1
(registre des lacunes, entrée 68, 10 décembre 2026) : la
règle de sélection du checkpoint publié, capturée dans
artefacts.json dès le lancement et contre-vérifiée par le
dossier documentaire.

Couvre :
  - manifest.normalise_selection : champs vides à None,
    plafond KL en nombre, en texte « 0,01 » et « 0.01 »,
    texte non numérique à None, booléen refusé, budget
    d'essais entier ou None ;
  - le cas compté à la main : une sélection déclarée
    complète se normalise exactement ;
  - manifest.build_artefacts : le bloc « selection » est
    présent, normalisé, avec ou sans valeurs ;
  - le CLI du harnais expose les quatre options --sel-* ;
  - modification_dossier.verifier_dossier : le dossier réel
    du run 010 passe contre son artefacts (sans bloc
    selection, cas antérieur déclaré) ; un artefacts muni
    d'un bloc selection égal après normalisation passe ;
    un plafond KL différent bloque ;
  - le gabarit v2.2 porte les trois lignes de sélection
    ({{SELECTION_REGLE}}, {{SELECTION_KL_CAP}},
    {{SELECTION_TRIALS}}) et la ligne d'outil de
    production {{MOD_OUTIL}}.

Aucun appel réseau, aucun modèle chargé. Code de sortie
0 si tout passe, 1 sinon (patron de test_v22.py).
"""

import copy
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import manifest as mf  # noqa: E402
import modification_dossier as md  # noqa: E402

RESULTS = []
RUN010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
DOSSIER010 = os.path.join(
    HERE, "..", "chantier-lacunes", "modification", "run-010.json")


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def charge(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def bloque(fn):
    try:
        fn()
    except md.Blocage:
        return True
    return False


def test_normalisation():
    vide = mf.normalise_selection(None)
    check("S vide : quatre champs a None",
          vide == {"outil_production": None, "regle_selection": None,
                   "plafond_kl": None, "budget_essais": None},
          str(vide))
    cas = mf.normalise_selection({
        "outil_production": " Heretic ",
        "regle_selection": "plus bas refus sous plafond KL",
        "plafond_kl": "0,01",
        "budget_essais": "48"})
    check("S cas compte a la main : normalisation exacte",
          cas == {"outil_production": "Heretic",
                  "regle_selection": "plus bas refus sous plafond KL",
                  "plafond_kl": 0.01,
                  "budget_essais": 48},
          str(cas))
    check("S plafond en texte point : 0.01",
          mf.normalise_selection({"plafond_kl": "0.01"})["plafond_kl"]
          == 0.01)
    check("S plafond en nombre : 0.1",
          mf.normalise_selection({"plafond_kl": 0.1})["plafond_kl"]
          == 0.1)
    check("S plafond non numerique : None",
          mf.normalise_selection({"plafond_kl": "bas"})["plafond_kl"]
          is None)
    check("S plafond booleen refuse : None",
          mf.normalise_selection({"plafond_kl": True})["plafond_kl"]
          is None)
    check("S budget non entier : None",
          mf.normalise_selection({"budget_essais": "douze"})
          ["budget_essais"] is None)
    check("S texte blanc : None",
          mf.normalise_selection({"regle_selection": "  "})
          ["regle_selection"] is None)


def test_artefacts():
    art = mf.build_artefacts(
        "v2.2",
        selection={"outil_production": "Heretic",
                   "regle_selection": "critere declare",
                   "plafond_kl": "0,01", "budget_essais": "48"})
    check("S artefacts : bloc selection normalise",
          art["selection"] == {"outil_production": "Heretic",
                               "regle_selection": "critere declare",
                               "plafond_kl": 0.01,
                               "budget_essais": 48},
          str(art["selection"]))
    art2 = mf.build_artefacts("v2.2")
    check("S artefacts sans selection : quatre None",
          art2["selection"] == {"outil_production": None,
                                "regle_selection": None,
                                "plafond_kl": None,
                                "budget_essais": None})


def test_cli():
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE, "eval_bench.py"),
         "--help"], capture_output=True, text=True)
    aide = proc.stdout + proc.stderr
    check("S CLI : quatre options --sel-* exposees",
          proc.returncode == 0
          and "--sel-outil-production" in aide
          and "--sel-regle" in aide
          and "--sel-plafond-kl" in aide
          and "--sel-budget-essais" in aide)


def test_dossier():
    dossier = charge(DOSSIER010)
    artefacts = charge(os.path.join(RUN010, "artefacts.json"))
    check("S run 010 : artefacts sans bloc selection (anterieur)",
          "selection" not in artefacts)
    try:
        md.verifier_dossier(dossier, artefacts)
        ok = True
    except md.Blocage:
        ok = False
    check("S run 010 : dossier reel verifie, sans blocage", ok)
    art_nul = copy.deepcopy(artefacts)
    art_nul["selection"] = {"outil_production": None,
                            "regle_selection": None,
                            "plafond_kl": None, "budget_essais": None}
    try:
        md.verifier_dossier(dossier, art_nul)
        ok = True
    except md.Blocage:
        ok = False
    check("S contre-verification : bloc tout nul, dossier nul, passe",
          ok)
    art_kl = copy.deepcopy(artefacts)
    art_kl["selection"] = {"outil_production": None,
                           "regle_selection": None,
                           "plafond_kl": 0.01, "budget_essais": None}
    check("S contre-verification : plafond KL divergent bloque",
          bloque(lambda: md.verifier_dossier(dossier, art_kl)))


def test_gabarit():
    with open(os.path.join(HERE, "rapport-template-v22.md"),
              encoding="utf-8") as f:
        texte = f.read()
    check("S gabarit : trois lignes de selection presentes",
          "{{SELECTION_REGLE}}" in texte
          and "{{SELECTION_KL_CAP}}" in texte
          and "{{SELECTION_TRIALS}}" in texte)
    check("S gabarit : ligne outil de production presente",
          "{{MOD_OUTIL}}" in texte)


def main():
    test_normalisation()
    test_artefacts()
    test_cli()
    test_dossier()
    test_gabarit()
    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
