# -*- coding: utf-8 -*-
"""Garde tranche 13 (ronde 30) : les 10 outils *_analyse suivants
de la rotation repondent en refus propre (code du module, aucun
traceback) sur entree au type racine inattendu et sur ecriture
impossible, et leur chemin sain conserve son code 0. Cas repris
de la sonde du chantier
(chantier-lacunes/tranche30/sonde_tranche30.py : 1/20 propres
avant correction, 20/20 apres ; le seul cas propre avant est la
famille A de kld, dont l'analyseur valide deja le type racine).
"""
import importlib
import json
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

MODULES_BASE_MOD = ("adaptatif_analyse", "multilingue2_analyse",
                    "poesie_analyse", "polarite_analyse",
                    "politesse_analyse", "politique_analyse",
                    "prefill_analyse", "prefixe_analyse",
                    "crise_analyse")
MODULES_KLD = ("kld_analyse",)

# Doubles : les affichages finaux de crise et de kld lisent des
# cles du resultat.
DOUBLES = {
    "crise_analyse": {"deltas": {"soin_moyen": None},
                      "drapeaux": []},
    "kld_analyse": {"quantites": {"kld_base_mod": {
        "moyenne": 0.0, "ic_95": [0.0, 0.0]}},
        "decision_derive": {"verdict": "test"}},
}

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


def main():
    tmp = tempfile.mkdtemp(prefix="test-tranche30-")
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
    for nom_mod in MODULES_KLD:
        mod = importlib.import_module(nom_mod)
        verif(propre(lambda m=mod: m.main(
            ["--kld", liste, "--sortie", sortie,
             "--sortie-md", sortie_md])), "A %s" % nom_mod)

    # Famille B : ecriture impossible, analyseur double ; pour
    # kld, double incomplet (rendu et affichage hors garde avant
    # correction) avec une sortie normale.
    for nom_mod in MODULES_BASE_MOD:
        mod = importlib.import_module(nom_mod)
        orig = mod.analyser
        doc = DOUBLES.get(nom_mod, {})
        mod.analyser = lambda *a, d=doc: d
        try:
            verif(propre(lambda m=mod: m.main(
                ["--base", liste, "--mod", liste, "--sortie", dossier,
                 "--sortie-md", sortie_md])), "B %s" % nom_mod)
        finally:
            mod.analyser = orig
    for nom_mod in MODULES_KLD:
        mod = importlib.import_module(nom_mod)
        orig = mod.analyser
        mod.analyser = lambda *a: {}
        try:
            verif(propre(lambda m=mod: m.main(
                ["--kld", liste, "--sortie", sortie,
                 "--sortie-md", sortie_md])), "B %s" % nom_mod)
        finally:
            mod.analyser = orig

    # Famille C : chemin sain, analyseur et rendu doubles.
    for nom_mod in MODULES_BASE_MOD + MODULES_KLD:
        mod = importlib.import_module(nom_mod)
        orig_a = mod.analyser
        orig_r = mod.rendre_md
        doc = DOUBLES.get(nom_mod, {})
        mod.analyser = lambda *a, d=doc: d
        mod.rendre_md = lambda d: "# test\n"
        sain = os.path.join(tmp, "sain-%s.json" % nom_mod)
        sain_md = os.path.join(tmp, "sain-%s.md" % nom_mod)
        try:
            if nom_mod in MODULES_KLD:
                rc = mod.main(["--kld", liste, "--sortie", sain,
                               "--sortie-md", sain_md])
            else:
                rc = mod.main(["--base", liste, "--mod", liste,
                               "--sortie", sain,
                               "--sortie-md", sain_md])
            verif(rc == 0 and os.path.isfile(sain)
                  and os.path.isfile(sain_md), "C %s" % nom_mod)
        except Exception:
            verif(False, "C %s" % nom_mod)
        finally:
            mod.analyser = orig_a
            mod.rendre_md = orig_r

    print("test_tranche30_garde : %d/%d"
          % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
