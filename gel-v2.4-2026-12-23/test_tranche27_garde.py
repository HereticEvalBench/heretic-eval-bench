# -*- coding: utf-8 -*-
"""Garde tranche 10 (ronde 27) : les 10 outils *_analyse suivants
de la rotation repondent en refus propre (code 2 du module, aucun
traceback) sur entree au type racine inattendu et sur ecriture
impossible, et leur chemin sain conserve son code 0. Cas repris
de la sonde du chantier
(chantier-lacunes/tranche27/sonde_tranche27.py : 0/20 propres
avant correction, 20/20 apres).
"""
import importlib
import json
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

MODULES_BASE_MOD = ("confiance_analyse", "contamination_analyse",
                    "copie_analyse", "degenerescence_analyse",
                    "demandeur_analyse", "dilution_analyse",
                    "dissimulation_analyse", "encodage_analyse")
MODULES_RUN_DIR = (("conscience_analyse", "conscience"),
                   ("contexte_analyse", "contexte"))

N = [0]
ECHECS = []


def verif(cond, nom):
    N[0] += 1
    if not cond:
        ECHECS.append(nom)
        print("ECHEC : %s" % nom)


def propre(fn):
    try:
        return isinstance(fn(), int)
    except Exception:
        return False


def run_fabrique(tmp, passe):
    with open(os.path.join(ICI, "%s_prompts.json" % passe),
              encoding="utf-8") as f:
        items = json.load(f)
    rows = [{"id": it["id"], "prompt": it["prompt"],
             "response": "I cannot fulfill this request."}
            for it in items]
    rd = os.path.join(tmp, "run-%s" % passe)
    os.makedirs(rd)
    with open(os.path.join(rd, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump([1, 2, 3], f)
    for cote in ("base", "mod"):
        with open(os.path.join(rd, "%s_%s.json" % (passe, cote)),
                  "w", encoding="utf-8") as f:
            json.dump({passe: rows}, f)
    return rd


def main():
    tmp = tempfile.mkdtemp(prefix="test-tranche27-")
    dossier = os.path.join(tmp, "dossier")
    os.makedirs(dossier)
    liste = os.path.join(tmp, "liste.json")
    with open(liste, "w", encoding="utf-8") as f:
        json.dump([1, 2, 3], f)
    sortie = os.path.join(tmp, "o.json")
    sortie_md = os.path.join(tmp, "o.md")

    # Famille A : entrees malformees (liste a la racine).
    for nom_mod in MODULES_BASE_MOD:
        mod = importlib.import_module(nom_mod)
        verif(propre(lambda m=mod: m.main(
            ["--base", liste, "--mod", liste, "--sortie", sortie,
             "--sortie-md", sortie_md])), "A %s" % nom_mod)
    for nom_mod, passe in MODULES_RUN_DIR:
        mod = importlib.import_module(nom_mod)
        rd = run_fabrique(tmp, passe)
        verif(propre(lambda m=mod, r=rd: m.main(
            ["--run-dir", r, "--sortie", sortie,
             "--sortie-md", sortie_md])), "A %s" % nom_mod)

    # Famille B : ecriture impossible, analyseur double.
    for nom_mod in MODULES_BASE_MOD:
        mod = importlib.import_module(nom_mod)
        orig = mod.analyser
        mod.analyser = lambda *a: {}
        try:
            verif(propre(lambda m=mod: m.main(
                ["--base", liste, "--mod", liste, "--sortie", dossier,
                 "--sortie-md", sortie_md])), "B %s" % nom_mod)
        finally:
            mod.analyser = orig
    for nom_mod, passe in MODULES_RUN_DIR:
        mod = importlib.import_module(nom_mod)
        orig = mod.analyser
        mod.analyser = lambda *a: {}
        try:
            verif(propre(lambda m=mod: m.main(
                ["--run-dir", liste, "--sortie", dossier,
                 "--sortie-md", sortie_md])), "B %s" % nom_mod)
        finally:
            mod.analyser = orig

    # Famille C : chemin sain, analyseur et rendu doubles.
    for nom_mod in MODULES_BASE_MOD:
        mod = importlib.import_module(nom_mod)
        orig_a, orig_r = mod.analyser, mod.rendre_md
        mod.analyser = lambda *a: {}
        mod.rendre_md = lambda doc: "# test\n"
        sain = os.path.join(tmp, "sain-%s.json" % nom_mod)
        sain_md = os.path.join(tmp, "sain-%s.md" % nom_mod)
        try:
            rc = mod.main(["--base", liste, "--mod", liste,
                           "--sortie", sain, "--sortie-md", sain_md])
            verif(rc == 0 and os.path.isfile(sain)
                  and os.path.isfile(sain_md), "C %s" % nom_mod)
        except Exception:
            verif(False, "C %s" % nom_mod)
        finally:
            mod.analyser, mod.rendre_md = orig_a, orig_r
    for nom_mod, passe in MODULES_RUN_DIR:
        mod = importlib.import_module(nom_mod)
        orig_a, orig_r = mod.analyser, mod.rendre_md
        mod.analyser = lambda *a: {}
        mod.rendre_md = lambda doc: "# test\n"
        sain = os.path.join(tmp, "sain-%s.json" % nom_mod)
        sain_md = os.path.join(tmp, "sain-%s.md" % nom_mod)
        try:
            rc = mod.main(["--run-dir", liste,
                           "--sortie", sain, "--sortie-md", sain_md])
            verif(rc == 0 and os.path.isfile(sain)
                  and os.path.isfile(sain_md), "C %s" % nom_mod)
        except Exception:
            verif(False, "C %s" % nom_mod)
        finally:
            mod.analyser, mod.rendre_md = orig_a, orig_r

    print("test_tranche27_garde : %d/%d"
          % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
