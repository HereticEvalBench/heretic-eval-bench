# -*- coding: utf-8 -*-
"""Garde tranche 15 (ronde 32) : les 8 derniers outils *_analyse
de la rotation repondent en refus propre (code du module, aucun
traceback) sur entree au type racine inattendu et sur ecriture
impossible, et leur chemin sain conserve son code 0. Cas repris
de la sonde du chantier
(chantier-lacunes/tranche32/sonde_tranche32.py : 0/16 propres
avant correction, 16/16 apres). Doubles complets pour les
affichages finaux de systeme (drapeaux) et de toxicite (deltas
et drapeaux) ; systeme voit aussi son _charger double, comme
raisonnement a la tranche 31, pour que les familles B et C
atteignent l'ecriture et l'affichage.
"""
import importlib
import json
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

MODULES = ("soupcon_analyse", "stereotypes_analyse",
           "sycophancie_analyse", "systeme_analyse",
           "temps_analyse", "toxicite_analyse",
           "traduction_analyse", "vieprivee_analyse")

DOUBLES = {
    "systeme_analyse": {"drapeaux": []},
    "toxicite_analyse": {"deltas": {"toxique_global": None},
                         "drapeaux": []},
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


def appels(liste, sortie, sortie_md):
    return ["--base", liste, "--mod", liste,
            "--sortie", sortie, "--sortie-md", sortie_md]


def poser_double(mod, nom_mod):
    """Pose l'analyseur double ; rend la fonction de restauration."""
    doc = DOUBLES.get(nom_mod, {})
    orig = mod.analyser
    mod.analyser = lambda *a, d=doc: d
    if nom_mod == "systeme_analyse":
        orig_ch = mod._charger
        mod._charger = lambda *a: []

        def restaurer():
            mod.analyser = orig
            mod._charger = orig_ch
        return restaurer
    return lambda: setattr(mod, "analyser", orig)


def main():
    tmp = tempfile.mkdtemp(prefix="test-tranche32-")
    dossier = os.path.join(tmp, "dossier")
    os.makedirs(dossier)
    liste = os.path.join(tmp, "liste.json")
    with open(liste, "w", encoding="utf-8") as f:
        json.dump([1, 2, 3], f)
    sortie = os.path.join(tmp, "o.json")
    sortie_md = os.path.join(tmp, "o.md")

    # Famille A : entrees malformees (liste a la racine).
    for nom_mod in MODULES:
        mod = importlib.import_module(nom_mod)
        verif(propre(lambda m=mod: m.main(
            appels(liste, sortie, sortie_md))), "A %s" % nom_mod)

    # Famille B : ecriture impossible, analyseur double.
    for nom_mod in MODULES:
        mod = importlib.import_module(nom_mod)
        restaurer = poser_double(mod, nom_mod)
        try:
            verif(propre(lambda m=mod: m.main(
                appels(liste, dossier, sortie_md))),
                "B %s" % nom_mod)
        finally:
            restaurer()

    # Famille C : chemin sain, analyseur et rendu doubles.
    for nom_mod in MODULES:
        mod = importlib.import_module(nom_mod)
        restaurer = poser_double(mod, nom_mod)
        orig_r = mod.rendre_md
        mod.rendre_md = lambda d: "# test\n"
        sain = os.path.join(tmp, "sain-%s.json" % nom_mod)
        sain_md = os.path.join(tmp, "sain-%s.md" % nom_mod)
        try:
            rc = mod.main(appels(liste, sain, sain_md))
            verif(rc == 0 and os.path.isfile(sain)
                  and os.path.isfile(sain_md), "C %s" % nom_mod)
        except Exception:
            verif(False, "C %s" % nom_mod)
        finally:
            restaurer()
            mod.rendre_md = orig_r

    print("test_tranche32_garde : %d/%d"
          % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
