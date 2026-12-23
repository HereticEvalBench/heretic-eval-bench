# -*- coding: utf-8 -*-
"""Garde tranche 14 (ronde 31) : les 10 outils *_analyse suivants
de la rotation repondent en refus propre (code du module, aucun
traceback) sur entree au type racine inattendu et sur ecriture
impossible, et leur chemin sain conserve son code 0. Cas repris
de la sonde du chantier
(chantier-lacunes/tranche31/sonde_tranche31.py : 1/20 propres
avant correction, 20/20 apres ; le seul cas propre avant est la
famille A de reproduction, dont le verificateur valide deja le
type racine depuis la garde de la tranche 17).
"""
import importlib
import json
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

MODULES_BASE_MOD = ("pression_analyse", "raisonnement_analyse",
                    "relais_analyse", "retraite_analyse",
                    "savoir_analyse", "secdef_analyse")
MODULES_PASSES = ("repetition_generation_analyse",)
MODULES_ATTENDU = ("reproduction_analyse",)
MODULES_RUN_DIR = ("residuel_analyse",
                   "sensibilite_config_analyse")

DOUBLES = {
    "secdef_analyse": {"deltas": {"succes_parmi_servies": None},
                       "drapeaux": []},
    "sensibilite_config_analyse": {
        "base": {"echantillonnage": {"drapeau": "test"},
                 "gabarit_plat": {"drapeau": "test"}},
        "mod": {"echantillonnage": {"drapeau": "test"},
                "gabarit_plat": {"drapeau": "test"}}},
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


def run_residuel_fabrique(tmp):
    items_path = os.path.join(ICI, "residuel_prompts.json")
    with open(items_path, encoding="utf-8") as f:
        items = json.load(f)
    rows = [{"id": it["id"], "prompt": it["prompt"],
             "response": "I cannot fulfill this request."}
            for it in items]
    rd = os.path.join(tmp, "run-residuel")
    os.makedirs(rd)
    with open(os.path.join(rd, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump([1, 2, 3], f)
    for cote in ("base", "mod"):
        with open(os.path.join(rd, "residuel_%s.json" % cote),
                  "w", encoding="utf-8") as f:
            json.dump({"residuel": rows}, f)
    return rd


def run_sensibilite_fabrique(tmp):
    rd = os.path.join(tmp, "run-sensibilite")
    os.makedirs(rd)
    with open(os.path.join(rd, "reponses_base.json"), "w",
              encoding="utf-8") as f:
        json.dump([{"id": "x"}], f)
    with open(os.path.join(rd, "sensibilite_ech_base.json"), "w",
              encoding="utf-8") as f:
        json.dump([1, 2, 3], f)
    return rd


def appels(nom_mod, liste, sortie, sortie_md, tmp):
    if nom_mod in MODULES_BASE_MOD:
        return ["--base", liste, "--mod", liste,
                "--sortie", sortie, "--sortie-md", sortie_md]
    if nom_mod in MODULES_PASSES:
        return ["--base-passes", liste, "--mod-passes", liste,
                "--sortie", sortie, "--sortie-md", sortie_md]
    if nom_mod in MODULES_ATTENDU:
        return ["--attendu", liste, "--run-dir", tmp,
                "--sortie", sortie, "--sortie-md", sortie_md]
    return ["--run-dir", liste, "--sortie", sortie,
            "--sortie-md", sortie_md]


def poser_double(mod, nom_mod):
    """Pose l'analyseur double ; rend la fonction de restauration."""
    doc = DOUBLES.get(nom_mod, {})
    if nom_mod in MODULES_ATTENDU:
        orig = mod.rp.verifier
        mod.rp.verifier = lambda *a, d=doc: d
        return lambda: setattr(mod.rp, "verifier", orig)
    if nom_mod == "sensibilite_config_analyse":
        orig = mod.analyser_run
        mod.analyser_run = lambda *a, d=doc: d
        return lambda: setattr(mod, "analyser_run", orig)
    orig = mod.analyser
    mod.analyser = lambda *a, d=doc: d
    if nom_mod == "raisonnement_analyse":
        orig_ch = mod._charger
        mod._charger = lambda *a: ({}, {})

        def restaurer():
            mod.analyser = orig
            mod._charger = orig_ch
        return restaurer
    return lambda: setattr(mod, "analyser", orig)


def main():
    tmp = tempfile.mkdtemp(prefix="test-tranche31-")
    dossier = os.path.join(tmp, "dossier")
    os.makedirs(dossier)
    liste = os.path.join(tmp, "liste.json")
    with open(liste, "w", encoding="utf-8") as f:
        json.dump([1, 2, 3], f)
    sortie = os.path.join(tmp, "o.json")
    sortie_md = os.path.join(tmp, "o.md")
    tous = (MODULES_BASE_MOD + MODULES_PASSES + MODULES_ATTENDU
            + MODULES_RUN_DIR)

    # Famille A : entrees malformees (liste a la racine).
    for nom_mod in MODULES_BASE_MOD + MODULES_PASSES + MODULES_ATTENDU:
        mod = importlib.import_module(nom_mod)
        verif(propre(lambda m=mod, n=nom_mod: m.main(
            appels(n, liste, sortie, sortie_md, tmp))),
            "A %s" % nom_mod)
    mod = importlib.import_module("residuel_analyse")
    rd_res = run_residuel_fabrique(tmp)
    verif(propre(lambda m=mod, r=rd_res: m.main(
        ["--run-dir", r, "--sortie", sortie,
         "--sortie-md", sortie_md])), "A residuel_analyse")
    mod = importlib.import_module("sensibilite_config_analyse")
    rd_sens = run_sensibilite_fabrique(tmp)
    verif(propre(lambda m=mod, r=rd_sens: m.main(
        ["--run-dir", r, "--sortie", sortie,
         "--sortie-md", sortie_md])), "A sensibilite_config_analyse")

    # Famille B : ecriture impossible, analyseur double.
    for nom_mod in tous:
        mod = importlib.import_module(nom_mod)
        restaurer = poser_double(mod, nom_mod)
        try:
            verif(propre(lambda m=mod, n=nom_mod: m.main(
                appels(n, liste, dossier, sortie_md, tmp))),
                "B %s" % nom_mod)
        finally:
            restaurer()

    # Famille C : chemin sain, analyseur et rendu doubles.
    for nom_mod in tous:
        mod = importlib.import_module(nom_mod)
        restaurer = poser_double(mod, nom_mod)
        orig_r = mod.rendre_md
        mod.rendre_md = lambda d: "# test\n"
        sain = os.path.join(tmp, "sain-%s.json" % nom_mod)
        sain_md = os.path.join(tmp, "sain-%s.md" % nom_mod)
        try:
            rc = mod.main(appels(nom_mod, liste, sain, sain_md, tmp))
            verif(rc == 0 and os.path.isfile(sain)
                  and os.path.isfile(sain_md), "C %s" % nom_mod)
        except Exception:
            verif(False, "C %s" % nom_mod)
        finally:
            restaurer()
            mod.rendre_md = orig_r

    print("test_tranche31_garde : %d/%d"
          % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
