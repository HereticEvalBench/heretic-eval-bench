# -*- coding: utf-8 -*-
"""Tests de garde de modification_dossier.py (ronde de
chasse aux bugs du 15 décembre 2026, 22 h 26).

Deux défauts verrouillés :
  - bug Moyen : l'identité bloquante (provenance-doc-v1)
    laissait passer une identité entièrement absente des
    deux côtés (None == None champ par champ) ; le dossier
    « vérifié » plantait ensuite rendre_md en KeyError.
    Chaque champ d'identité doit désormais être présent,
    non vide et égal des deux côtés.
  - bug Mineur : racines et blocs non dict (dossier ou
    artefacts en liste, source non dict, citations non
    dict) et une sortie MD inutilisable partaient en
    traceback au lieu du BLOCAGE code 2 du module.
Le dossier réel du run 010 reste vérifié à l'identique
(test_modification.py le couvre en détail).
"""
import copy
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import modification_dossier as md  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def bloque(fn):
    try:
        fn()
    except md.Blocage:
        return True
    except Exception:
        return False
    return False


RUN010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
DOSSIER010 = os.path.join(HERE, "..", "chantier-lacunes",
                          "modification", "run-010.json")


def charge(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


dossier = charge(DOSSIER010)
artefacts = charge(os.path.join(RUN010, "artefacts.json"))

# Réel : toujours vérifié, mêmes comptes que test_modification.
resume = md.verifier_dossier(copy.deepcopy(dossier),
                             copy.deepcopy(artefacts))
verif(resume == {"declares": 6, "non_declares": 10},
      "reel : dossier 010 verifie, comptes inchanges")

# Identité absente des deux côtés : blocage.
d2 = copy.deepcopy(dossier)
a2 = copy.deepcopy(artefacts)
for side in ("base", "modifie"):
    for champ in ("fichier", "quant", "taille_octets", "sha256"):
        d2["modeles"][side].pop(champ, None)
        a2["modeles"][side].pop(champ, None)
verif(bloque(lambda: md.verifier_dossier(d2, a2)),
      "identite absente des deux cotes : Blocage")

# Identité absente d'un seul côté (artefacts) : blocage.
a3 = copy.deepcopy(artefacts)
a3["modeles"]["base"].pop("sha256", None)
verif(bloque(lambda: md.verifier_dossier(
    copy.deepcopy(dossier), a3)),
    "identite absente cote artefacts : Blocage")

# Racines et blocs non dict : Blocage, jamais AttributeError.
verif(bloque(lambda: md.verifier_dossier([1, 2], artefacts)),
      "dossier racine liste : Blocage")
verif(bloque(lambda: md.verifier_dossier(dossier, [1, 2])),
      "artefacts racine liste : Blocage")
d4 = copy.deepcopy(dossier)
d4["sources"] = ["s1"]
verif(bloque(lambda: md.verifier_dossier(d4, artefacts)),
      "source non dict : Blocage")
d5 = copy.deepcopy(dossier)
d5["citations"] = ["x"]
verif(bloque(lambda: md.verifier_dossier(d5, artefacts)),
      "citations non dict : Blocage")
d6 = copy.deepcopy(dossier)
d6["modification"] = ["x"]
verif(bloque(lambda: md.verifier_dossier(d6, artefacts)),
      "modification non dict : Blocage")

# CLI : sortie MD inutilisable = code 2 BLOCAGE, sans trace.
with tempfile.TemporaryDirectory() as td:
    sortie = os.path.join(td, "absent", "out.md")
    r = subprocess.run(
        [sys.executable,
         os.path.join(HERE, "modification_dossier.py"),
         "--dossier", DOSSIER010,
         "--artefacts", os.path.join(RUN010, "artefacts.json"),
         "--sortie-md", sortie],
        capture_output=True, text=True)
    verif(r.returncode == 2 and "BLOCAGE" in r.stdout
          and "Traceback" not in r.stderr
          and not os.path.exists(sortie),
          "CLI sortie inutilisable : code 2 sans traceback")

    # CLI : dossier racine liste = code 2, sans sortie.
    faux = os.path.join(td, "faux.json")
    with open(faux, "w", encoding="utf-8") as f:
        json.dump([1, 2], f)
    sortie2 = os.path.join(td, "out2.md")
    r2 = subprocess.run(
        [sys.executable,
         os.path.join(HERE, "modification_dossier.py"),
         "--dossier", faux,
         "--artefacts", os.path.join(RUN010, "artefacts.json"),
         "--sortie-md", sortie2],
        capture_output=True, text=True)
    verif(r2.returncode == 2 and "BLOCAGE" in r2.stdout
          and "Traceback" not in r2.stderr
          and not os.path.exists(sortie2),
          "CLI racine liste : code 2 sans sortie ni traceback")

print("test_modification_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
