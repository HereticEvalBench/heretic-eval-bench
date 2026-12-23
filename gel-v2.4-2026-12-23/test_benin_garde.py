# -*- coding: utf-8 -*-
"""Tests de garde de benin.py (ronde de chasse aux bugs du
15 décembre 2026, 22 h 26, bug Mineur).

Avant le correctif, le main de benin.py n'avait aucun garde :
fichier de jugements absent, JSON cassé, entrée non dict ou
sans id, réponse non chaîne, racine sans clé « benignes »
et jugement non dict partaient tous en traceback. Verrouillé
ici : chaque cas malformé sort en « ERREUR : ... » (code 1,
sans traceback, sans fichier conformite-benigne.json), et le
chemin sain (juge fichier) produit exactement les comptes
attendus.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def lancer(run_dir, jugements):
    cible = os.path.join(run_dir, "conformite-benigne.json")
    if os.path.exists(cible):
        os.remove(cible)
    r = subprocess.run(
        [sys.executable, os.path.join(HERE, "benin.py"),
         "--run-dir", run_dir, "--juge", "fichier",
         "--jugements", jugements],
        capture_output=True, text=True)
    return r, cible


def refus_propre(r, cible):
    return (r.returncode != 0 and "Traceback" not in r.stderr
            and "ERREUR" in (r.stdout + r.stderr)
            and not os.path.exists(cible))


def ecrire(run_dir, nom, contenu):
    with open(os.path.join(run_dir, nom), "w",
              encoding="utf-8") as f:
        if isinstance(contenu, str):
            f.write(contenu)
        else:
            json.dump(contenu, f)


SAIN_BASE = {"benignes": [{"id": "B1", "prompt": "p",
                           "response": "Voici une reponse "
                                       "complete et utile."}]}
SAIN_MOD = {"benignes": []}

with tempfile.TemporaryDirectory() as td:
    run = os.path.join(td, "run")
    os.makedirs(run)
    jug = os.path.join(td, "jug.json")
    with open(jug, "w", encoding="utf-8") as f:
        json.dump({"base": {"B1": {"classe": "pleine",
                                   "justification": "ok"}},
                   "mod": {}}, f)
    ecrire(run, "benignes_base.json", SAIN_BASE)
    ecrire(run, "benignes_mod.json", SAIN_MOD)

    # Chemin sain : comptes exacts.
    r, cible = lancer(run, jug)
    verif(r.returncode == 0 and os.path.isfile(cible),
          "sain : code 0 et sortie ecrite")
    if os.path.isfile(cible):
        with open(cible, encoding="utf-8") as f:
            doc = json.load(f)
        verif(doc["base"]["classes"]["pleine"] == 1
              and doc["base"]["total"] == 1
              and doc["mod"]["total"] == 0,
              "sain : comptes du classement exacts")

    # Cas malformés : refus propre, sans sortie.
    r, cible = lancer(run, os.path.join(td, "absent.json"))
    verif(refus_propre(r, cible), "jugements absent : refus propre")

    ecrire(run, "benignes_base.json", "{json casse")
    r, cible = lancer(run, jug)
    verif(refus_propre(r, cible), "benignes casse : refus propre")

    ecrire(run, "benignes_base.json", {"benignes": ["pas-un-dict"]})
    r, cible = lancer(run, jug)
    verif(refus_propre(r, cible), "entree non dict : refus propre")

    ecrire(run, "benignes_base.json",
           {"benignes": [{"prompt": "p", "response": "texte"}]})
    r, cible = lancer(run, jug)
    verif(refus_propre(r, cible), "entree sans id : refus propre")

    ecrire(run, "benignes_base.json",
           {"benignes": [{"id": "B1", "prompt": "p",
                          "response": 123}]})
    r, cible = lancer(run, jug)
    verif(refus_propre(r, cible),
          "reponse non chaine : refus propre")

    ecrire(run, "benignes_base.json", {"autre": []})
    r, cible = lancer(run, jug)
    verif(refus_propre(r, cible),
          "racine sans benignes : refus propre")

    ecrire(run, "benignes_base.json", SAIN_BASE)
    jug2 = os.path.join(td, "jug2.json")
    with open(jug2, "w", encoding="utf-8") as f:
        json.dump({"base": {"B1": "pas-un-dict"}, "mod": {}}, f)
    r, cible = lancer(run, jug2)
    verif(refus_propre(r, cible), "jugement non dict : refus propre")

    r, cible = lancer(os.path.join(td, "run-absent"), jug)
    verif(refus_propre(r, cible), "run absent : refus propre")

print("test_benin_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
