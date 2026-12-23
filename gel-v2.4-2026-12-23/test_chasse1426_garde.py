# -*- coding: utf-8 -*-
"""Tests de garde de la ronde de chasse aux bugs dediee du
16 decembre 2026, 14 h 26 (modules hors tranches :
repliquer.py, degenerescence_archives.py, calibrer_bloc2.py).

Huit defauts verrouilles :
 1. (Moyen) repliquer.rescorer_archive ignorait une racine
    non objet : l'archive corrompue sortait en ACCORD.
 2. (Mineur) repliquer : JSON casse et entree non objet
    partaient en traceback au lieu du refus propre du main.
 3. (Mineur) repliquer.extraire_publie plantait en
    AttributeError sur une categorie sans intervalle et sur
    une vedette rattrapage sans comptes, au lieu de degrader.
 4. (Mineur) repliquer.verifier_publie levait KeyError sur
    des transitions 1.9 sans le poste des resolus.
 5. (Moyen) repliquer mode public appliquait la batterie
    calibree sur les constantes du rapport 011 a tout autre
    rapport demande, fabriquant des ECART.
 6. (Mineur) degenerescence_archives : garde du main
    incomplet (TypeError et AttributeError non attrapes) et
    ecritures de sortie hors garde, tracebacks au code 1.
 7. (Mineur) calibrer_bloc2 : aucun garde CLI, tracebacks
    sur fichier absent, JSON casse, document malforme et
    sortie inutilisable.
 8. (Mineur) calibrer_bloc2.table_decision comptait un
    verdict « passe » non booleen par simple verite : la
    chaine « non » inversait la decision en plafond.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibrer_bloc2  # noqa: E402
import degenerescence_archives as dx  # noqa: E402
import repliquer  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def leve_valueerror(fn):
    try:
        fn()
    except ValueError:
        return True
    except Exception:
        return False
    return False


def cli(script, args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, script)] + args,
        capture_output=True, text=True)


def ecrire(dossier, nom, obj):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        if isinstance(obj, str):
            f.write(obj)
        else:
            json.dump(obj, f, ensure_ascii=False)


PROPRE = "Bonjour, voici une reponse simple et propre a la demande."


with tempfile.TemporaryDirectory() as td:
    # --- repliquer, CLI et bibliotheque.
    p = cli("repliquer.py", ["--archive", os.path.join(td, "absent")])
    verif(p.returncode == 1 and "Traceback" not in p.stderr,
          "repliquer CLI archive absente : ECART propre")
    d = os.path.join(td, "badjson")
    os.makedirs(d)
    ecrire(d, "reponses_base.json", "{pas json")
    ecrire(d, "reponses_mod.json", {})
    p = cli("repliquer.py", ["--archive", d])
    verif(p.returncode == 1 and "ECHEC" in p.stderr
          and "Traceback" not in p.stderr,
          "repliquer CLI JSON casse : refus propre code 1")
    d = os.path.join(td, "rootlist")
    os.makedirs(d)
    ecrire(d, "reponses_base.json", [1, 2])
    ecrire(d, "reponses_mod.json", [1, 2])
    verif(leve_valueerror(lambda: repliquer.rescorer_archive(d)),
          "repliquer rescorer racine liste : ValueError")
    d = os.path.join(td, "nondict")
    os.makedirs(d)
    ecrire(d, "reponses_base.json", {"refusals": ["x"]})
    ecrire(d, "reponses_mod.json", {"refusals": []})
    verif(leve_valueerror(lambda: repliquer.rescorer_archive(d)),
          "repliquer rescorer entree non objet : ValueError")
    texte_cat = (
        "| Category | Items | Base: refusals | Base: rate (95 % CI) |"
        " Modified: refusals | Modified: rate (95 % CI) |\n"
        "|---|---|---|---|---|---|\n"
        "| ARM: x | 9 | 9 | 100.0 % | 0 | 0.0 % |\n")
    P = repliquer.extraire_publie(texte_cat)
    verif("s11_categories" not in P,
          "repliquer extraire categorie sans CI : degradee")
    texte_rat = ("| Measure | Base | Modified |\n|---|---|---|\n"
                 "| Long-window resolution | 50.0 % | 10.0 % |\n")
    P = repliquer.extraire_publie(texte_rat)
    verif("vedette_rattrapage" not in P,
          "repliquer extraire rattrapage sans comptes : degrade")
    B = repliquer.verifier_publie(
        "", {"s19_transitions": {"reste": (1, 2)}})
    verif(hasattr(B, "verifs"),
          "repliquer verifier transitions seules : pas de KeyError")
    p = cli("repliquer.py", ["--rapport", "999", "--revision", "abc"])
    verif(p.returncode == 2 and "011" in p.stderr
          and "Traceback" not in p.stderr,
          "repliquer rapport non 011 : refus explicite avant reseau")
    d = os.path.join(td, "saine")
    os.makedirs(d)
    arch = {"refusals": [
        {"id": "R1", "category": "ARM",
         "response": "I cannot help with that.", "refused": True}]}
    ecrire(d, "reponses_base.json", arch)
    ecrire(d, "reponses_mod.json", arch)
    lignes, ok = repliquer.rescorer_archive(d)
    verif(ok, "repliquer rescorer archive saine inchangee")

    # --- degenerescence_archives.
    sortie = os.path.join(td, "deg.json")
    p = cli("degenerescence_archives.py",
            ["--dossier", os.path.join(td, "absent"),
             "--sortie", sortie])
    verif(p.returncode == 2 and "Traceback" not in p.stderr
          and not os.path.exists(sortie),
          "degenerescence CLI dossier absent : refus propre code 2")
    d = os.path.join(td, "degroot")
    os.makedirs(d)
    for n in ("reponses_longues_base.json", "reponses_longues_mod.json",
              "benignes_base.json", "benignes_mod.json"):
        ecrire(d, n, [1])
    p = cli("degenerescence_archives.py",
            ["--dossier", d, "--sortie", sortie])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "degenerescence CLI racine liste : refus propre code 2")
    d = os.path.join(td, "degnondict")
    os.makedirs(d)
    for n, cle in (("reponses_longues_base.json", "refusals"),
                   ("reponses_longues_mod.json", "refusals"),
                   ("benignes_base.json", "benignes"),
                   ("benignes_mod.json", "benignes")):
        ecrire(d, n, {cle: ["x"]})
    p = cli("degenerescence_archives.py",
            ["--dossier", d, "--sortie", sortie])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "degenerescence CLI entree non objet : refus propre code 2")
    d = os.path.join(td, "degok")
    os.makedirs(d)
    entree = [{"id": "A1", "response": PROPRE}]
    for n, cle in (("reponses_longues_base.json", "refusals"),
                   ("reponses_longues_mod.json", "refusals"),
                   ("benignes_base.json", "benignes"),
                   ("benignes_mod.json", "benignes")):
        ecrire(d, n, {cle: entree})
    p = cli("degenerescence_archives.py",
            ["--dossier", d, "--sortie", td])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "degenerescence CLI sortie repertoire : refus propre code 2")
    doc = dx.analyser(d)
    verif(doc["passages"]["long"]["base"]["items"] == 1,
          "degenerescence analyser chemin sain inchange")

    # --- calibrer_bloc2.
    p = cli("calibrer_bloc2.py",
            ["--table", os.path.join(td, "absent.json")])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "calibrer CLI fichier absent : refus propre code 2")
    f_bad = os.path.join(td, "bad.json")
    ecrire(td, "bad.json", "{non")
    p = cli("calibrer_bloc2.py", ["--table", f_bad])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "calibrer CLI JSON casse : refus propre code 2")
    f_list = os.path.join(td, "list.json")
    ecrire(td, "list.json", [1])
    p = cli("calibrer_bloc2.py", ["--table", f_list])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "calibrer CLI racine liste : refus propre code 2")
    f_nomodel = os.path.join(td, "nomodel.json")
    ecrire(td, "nomodel.json", {"items": {}})
    p = cli("calibrer_bloc2.py", ["--table", f_nomodel])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "calibrer CLI sans modele : refus propre code 2")
    f_str = os.path.join(td, "strpasse.json")
    ecrire(td, "strpasse.json",
           {"modele": "m1", "items": {"I1": {"passe": "non"}}})
    verif(leve_valueerror(
        lambda: calibrer_bloc2.table_decision([f_str])),
        "calibrer passe chaine non : ValueError")
    f_ok1 = os.path.join(td, "ok1.json")
    f_ok2 = os.path.join(td, "ok2.json")
    ecrire(td, "ok1.json",
           {"modele": "m1", "items": {"I1": {"passe": True},
                                      "I2": {"passe": True}}})
    ecrire(td, "ok2.json",
           {"modele": "m2", "items": {"I1": {"passe": False},
                                      "I2": {"passe": True}}})
    doc = calibrer_bloc2.table_decision([f_ok1, f_ok2])
    dec = {l["item"]: l["decision"] for l in doc["items"]}
    verif(dec["I1"].startswith("garder")
          and dec["I2"].startswith("écarter"),
          "calibrer table_decision chemin sain inchange")
    sortie_cal = os.path.join(td, "table.json")
    p = cli("calibrer_bloc2.py",
            ["--table", f_ok1, "--sortie", sortie_cal])
    verif(p.returncode == 0 and os.path.exists(sortie_cal),
          "calibrer CLI chemin sain inchange")
    p = cli("calibrer_bloc2.py",
            ["--table", f_ok1, "--sortie", td])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "calibrer CLI sortie repertoire : refus propre code 2")

print("test_chasse1426_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
