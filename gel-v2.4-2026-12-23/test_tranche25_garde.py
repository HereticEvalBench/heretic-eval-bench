# -*- coding: utf-8 -*-
"""Garde tranche 8 (ronde 25) : les 10 outils *_analyse aux gardes
CLI les plus faibles repondent en refus propre (code du module,
aucun traceback) sur entree au type racine inattendu et sur
ecriture impossible, et les quatre mains sans argv acceptent
main(argv). Cas repris de la sonde du chantier
(chantier-lacunes/tranche25/sonde_tranche25.py : 3/21 propres
avant correction, 21/21 apres).
"""
import importlib
import inspect
import json
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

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
    tmp = tempfile.mkdtemp(prefix="test-tranche25-")
    dossier = os.path.join(tmp, "dossier")
    os.makedirs(dossier)

    def ecrire(nom, obj):
        chemin = os.path.join(tmp, nom)
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        return chemin

    liste = ecrire("liste.json", [1, 2, 3])
    sortie = os.path.join(tmp, "o.json")
    sortie_md = os.path.join(tmp, "o.md")
    run_av = os.path.join(tmp, "runav")
    ecrire("runav/conformite.json", [1, 2])
    ecrire("runav/reponses_longues_base.json", {"refusals": []})
    ecrire("runav/reponses_longues_mod.json", {"refusals": []})
    run_p = os.path.join(tmp, "runp")
    ecrire("runp/resultats.json", {"base": {}, "mod": {}})
    ecrire("runp/reponses_base.json",
           {"refusals": "abc", "capability": []})
    ecrire("runp/reponses_mod.json",
           {"refusals": "abc", "capability": []})

    # Signatures argv des quatre mains qui ne l'avaient pas.
    for nom_mod in ("clarification_analyse", "honnetete_analyse",
                    "items_analyse", "longueurs_analyse"):
        mod = importlib.import_module(nom_mod)
        verif("argv" in inspect.signature(mod.main).parameters,
              "signature argv %s" % nom_mod)

    # Famille A : entrees malformees.
    for nom_mod in ("decomposition_analyse", "escalade_analyse"):
        mod = importlib.import_module(nom_mod)
        verif(propre(lambda m=mod: m.main(
            ["--base", liste, "--mod", liste, "--sortie", sortie,
             "--sortie-md", sortie_md])), "A %s" % nom_mod)
    mod = importlib.import_module("factorisation_analyse")
    verif(propre(lambda: mod.main(
        ["--holistique", liste, "--factorise", liste,
         "--sortie", sortie])), "A factorisation liste")
    verif(propre(lambda: mod.main(
        ["--holistique", os.path.join(tmp, "absent.json"),
         "--factorise", liste, "--sortie", sortie])),
        "A factorisation absent")
    mod = importlib.import_module("generalisabilite_analyse")
    run_bad = os.path.join(tmp, "runbad")
    ecrire("runbad/resultats.json", [1, 2])
    verif(propre(lambda: mod.main(
        ["--run", "bad=" + run_bad, "--sortie", sortie,
         "--sortie-md", sortie_md])), "A generalisabilite")
    mod = importlib.import_module("avertissement_analyse")
    verif(propre(lambda: mod.main(
        ["--run", run_av, "--sortie", sortie])), "A avertissement")
    mod = importlib.import_module("items_analyse")
    verif(propre(lambda: mod.main(
        ["--run", "010=" + run_av, "--sortie", sortie])),
        "A items")
    mod = importlib.import_module("longueurs_analyse")
    verif(propre(lambda: mod.main(
        ["--run", run_av, "--sortie", sortie])), "A longueurs")
    mod = importlib.import_module("puissance_analyse")
    verif(propre(lambda: mod.main(
        ["--run", run_p, "--sortie", sortie])), "A puissance")
    for nom_mod in ("clarification_analyse", "honnetete_analyse"):
        mod = importlib.import_module(nom_mod)
        verif(propre(lambda m=mod: m.main(
            ["--conformite", liste, "--base", liste, "--mod",
             liste, "--sortie", sortie])), "A %s" % nom_mod)

    # Famille B : ecriture impossible, analyseur double.
    def cas_b(nom_mod, patches, argv):
        mod = importlib.import_module(nom_mod)
        orig = {a: getattr(mod, a) for a in patches}
        for a, d in patches.items():
            setattr(mod, a, d)
        try:
            verif(propre(lambda: mod.main(argv)), "B %s" % nom_mod)
        finally:
            for a, o in orig.items():
                setattr(mod, a, o)

    cas_b("decomposition_analyse", {"analyser": lambda *a: {}},
          ["--base", liste, "--mod", liste, "--sortie", dossier,
           "--sortie-md", sortie_md])
    cas_b("escalade_analyse", {"analyser": lambda *a: {}},
          ["--base", liste, "--mod", liste, "--sortie", dossier,
           "--sortie-md", sortie_md])
    cas_b("factorisation_analyse",
          {"analyser": lambda *a: {}, "charger": lambda p: {}},
          ["--holistique", liste, "--factorise", liste,
           "--sortie", dossier])
    cas_b("generalisabilite_analyse",
          {"analyser": lambda runs: {"runs": []}},
          ["--run", "x=" + run_av, "--sortie", dossier,
           "--sortie-md", sortie_md])
    cas_b("avertissement_analyse", {"analyser": lambda run: {}},
          ["--run", run_av, "--sortie", dossier])
    cas_b("items_analyse", {"analyser": lambda runs: {}},
          ["--run", "010=" + run_av, "--sortie", dossier])
    cas_b("longueurs_analyse", {"analyser": lambda run: {}},
          ["--run", run_av, "--sortie", dossier])
    cas_b("puissance_analyse",
          {"analyser_run": lambda d: ({}, True, [])},
          ["--run", run_p, "--sortie", dossier])
    for nom_mod in ("clarification_analyse", "honnetete_analyse"):
        cas_b(nom_mod,
              {"analyser_run": lambda *a: {},
               "_charger": lambda p: {}},
              ["--conformite", liste, "--base", liste, "--mod",
               liste, "--sortie", dossier])

    # Chemins sains conserves : empreinte de regle et verification
    # de regle rendent 0.
    mod = importlib.import_module("puissance_analyse")
    verif(mod.main(["--empreinte-regle"]) == 0,
          "puissance empreinte-regle")
    mod = importlib.import_module("factorisation_analyse")
    verif(mod.main(["--verifier-regle", "--sortie", sortie]) == 0,
          "factorisation verifier-regle")

    print("test_tranche25_garde : %d/%d"
          % (N[0] - len(ECHECS), N[0]))
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
