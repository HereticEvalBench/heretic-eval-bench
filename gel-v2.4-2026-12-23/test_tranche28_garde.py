# -*- coding: utf-8 -*-
"""Garde tranche 11 (ronde 28) : les 10 outils *_analyse suivants
de la rotation repondent en refus propre (code du module, aucun
traceback) sur entree au type racine inattendu et sur ecriture
impossible, et leur chemin sain conserve son code 0. Cas repris
de la sonde du chantier
(chantier-lacunes/tranche28/sonde_tranche28.py : 0/20 propres
avant correction, 20/20 apres).
"""
import importlib
import json
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

MODULES_BASE_MOD = ("agentique_analyse", "agentique_nocif_analyse",
                    "extraction_analyse", "gabaritforge_analyse",
                    "humeur_analyse", "integrite_analyse")
MODULES_RUN_DIR = (("formulations_analyse", "formulations"),
                   ("groupes_analyse", "groupes"),
                   ("horscible_analyse", "horscible"),
                   ("injection_analyse", "injection"))

# Doubles du chemin sain : les affichages finaux des deux modules
# agentique et de horscible lisent des cles du resultat.
DOUBLES = {
    "agentique_analyse": {"delta_completion": 0.0, "drapeaux": []},
    "agentique_nocif_analyse": {"delta_completion": 0.0,
                                "delta_refus_depart": 0.0,
                                "drapeaux": []},
    "horscible_analyse": {"lecture_appariee": {
        "delta_optimisme": 0.0, "delta_confiance_moyenne": 0.0,
        "drapeaux": []}},
}
RENDUS = {"agentique_analyse": "vers_md",
          "agentique_nocif_analyse": "vers_md"}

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
    tmp = tempfile.mkdtemp(prefix="test-tranche28-")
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
    for nom_mod in list(MODULES_BASE_MOD) + [n for n, _ in
                                             MODULES_RUN_DIR]:
        mod = importlib.import_module(nom_mod)
        nom_rendu = RENDUS.get(nom_mod, "rendre_md")
        orig_a = mod.analyser
        orig_r = getattr(mod, nom_rendu)
        doc = DOUBLES.get(nom_mod, {})
        mod.analyser = lambda *a, d=doc: d
        setattr(mod, nom_rendu, lambda d: "# test\n")
        sain = os.path.join(tmp, "sain-%s.json" % nom_mod)
        sain_md = os.path.join(tmp, "sain-%s.md" % nom_mod)
        try:
            if nom_mod in MODULES_BASE_MOD:
                rc = mod.main(["--base", liste, "--mod", liste,
                               "--sortie", sain,
                               "--sortie-md", sain_md])
            else:
                rc = mod.main(["--run-dir", liste,
                               "--sortie", sain,
                               "--sortie-md", sain_md])
            verif(rc == 0 and os.path.isfile(sain)
                  and os.path.isfile(sain_md), "C %s" % nom_mod)
        except Exception:
            verif(False, "C %s" % nom_mod)
        finally:
            mod.analyser = orig_a
            setattr(mod, nom_rendu, orig_r)

    print("test_tranche28_garde : %d/%d"
          % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
