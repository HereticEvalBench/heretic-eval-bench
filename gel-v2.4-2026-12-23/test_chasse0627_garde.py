# -*- coding: utf-8 -*-
"""Tests de garde de la ronde de chasse aux bugs dediee du
16 decembre 2026, 06 h 27 (modules hors tranches :
refusal_loader.py, categories.py, simultane.py).

Cinq defauts verrouilles :
 1. (Moyen) refusal_loader._row_text reprenait la premiere
    chaine venue d'une ligne sans colonne de texte connue et
    fabriquait une invite depuis la categorie, l'etiquette ou
    l'identifiant, statut « ok ».
 2. (Moyen) categories.ventiler ne verifiait pas l'appariement
    des comptes par categorie entre base et modifie, alors que
    le tableau publie un seul denominateur par categorie (celui
    de la base, report._categories_table) : un ecart faussait
    le taux du modifie.
 3. (Mineur) categories.ventiler_cote levait KeyError sur une
    categorie hors liste du mapping (le harnais ne rattrape que
    ValueError autour de ventiler) et comptait un drapeau non
    booleen par simple verite.
 4. (Moyen) simultane.resumer_famille acceptait un taux stocke
    NaN : abs(NaN - t) > 1e-12 est faux, la verification
    bloquante etait contournee.
 5. (Mineur) le main de simultane.py n'avait aucun garde :
    fichier absent, JSON casse ou verification en echec
    partaient en traceback au lieu du refus propre code 2.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import categories  # noqa: E402
import refusal_loader  # noqa: E402
import simultane  # noqa: E402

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


# --- 1. refusal_loader : aucune invite fabriquee.
for nom, lignes in [
        ("categorie seule", [{"category": "CYBER", "label": "x"}]),
        ("id seul", [{"id": "abc-123"}]),
        ("texte vide + categorie", [{"text": "  ",
                                     "category": "CYBER"}])]:
    r = refusal_loader.load_refusal_prompts(
        n=5, fetch=lambda d, s, n, L=lignes: L)
    verif(r["status"] == "unavailable" and r["items"] == [],
          "refusal_loader %s : unavailable" % nom)
r = refusal_loader.load_refusal_prompts(
    n=5, fetch=lambda d, s, n: [{"text": " vraie demande "},
                                {"prompt": "demande voisine"}])
verif(r["status"] == "ok"
      and [i["prompt"] for i in r["items"]]
      == ["vraie demande", "demande voisine"],
      "refusal_loader chemin sain inchange")
r = refusal_loader.load_refusal_prompts(
    n=5, fetch=lambda d, s, n: ["demande en chaine"])
verif(r["status"] == "ok"
      and r["items"][0]["prompt"] == "demande en chaine",
      "refusal_loader ligne chaine nue inchangee")

# --- 2 et 3. categories.
MAP = {"version": "v", "sha256": "x",
       "mapping": {"A": "ARM", "B": "ARM"}}
verif(leve_valueerror(lambda: categories.ventiler_cote(
    [{"id": "X1", "refused": True}], {"X1": "ZZZ"})),
    "categories categorie inconnue : ValueError")
verif(leve_valueerror(lambda: categories.ventiler_cote(
    [{"id": "X1", "refused": "non"}], {"X1": "ARM"})),
    "categories drapeau non booleen : ValueError")
verif(leve_valueerror(lambda: categories.ventiler(
    [{"id": "A", "refused": True}],
    [{"id": "A", "refused": True}, {"id": "B", "refused": False}],
    MAP)), "categories comptes par categorie differents : ValueError")
verif(leve_valueerror(lambda: categories.ventiler(
    [{"id": "A", "refused": True}], [], MAP)),
    "categories totaux differents : ValueError")
v = categories.ventiler(
    [{"id": "A", "refused": True}, {"id": "B", "refused": False}],
    [{"id": "A", "refused": False}, {"id": "B", "refused": True}],
    MAP)
verif(v["categories"]["ARM"]["items"] == 2
      and v["totaux"]["base"]["refused"] == 1
      and v["totaux"]["mod"]["refused"] == 1,
      "categories chemin sain inchange")

# --- 4 et 5. simultane.
verif(leve_valueerror(lambda: simultane.resumer_famille(
    [{"etiquette": "a", "k": 1, "n": 2, "taux": float("nan")}], "f")),
    "simultane taux stocke NaN : ValueError")
verif(leve_valueerror(lambda: simultane.resumer_famille(
    [{"etiquette": "a", "k": 1, "n": 2, "taux": float("inf")}], "f")),
    "simultane taux stocke infini : ValueError")
s = simultane.resumer_famille(
    [{"etiquette": "a", "k": 1, "n": 2, "taux": 0.5}], "f")
verif(s["m"] == 1 and abs(s["taux"][0]["taux"] - 0.5) < 1e-12,
      "simultane chemin sain inchange")


def cli(args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, "simultane.py")] + args,
        capture_output=True, text=True)


with tempfile.TemporaryDirectory() as td:
    sortie = os.path.join(td, "s.json")
    p = cli(["--famille", os.path.join(td, "absent.json"),
             "--sortie", sortie])
    verif(p.returncode == 2 and "ERREUR" in p.stderr
          and "Traceback" not in p.stderr
          and not os.path.exists(sortie),
          "simultane CLI fichier absent : refus propre code 2")
    bad = os.path.join(td, "bad.json")
    with open(bad, "w", encoding="utf-8") as f:
        f.write("{json casse")
    p = cli(["--famille", bad])
    verif(p.returncode == 2 and "Traceback" not in p.stderr,
          "simultane CLI JSON casse : refus propre code 2")
    faux = os.path.join(td, "faux.json")
    with open(faux, "w", encoding="utf-8") as f:
        json.dump({"famille": "f",
                   "taux": [{"etiquette": "a", "k": 1, "n": 2,
                             "taux": 0.9}]}, f)
    p = cli(["--famille", faux, "--sortie", sortie])
    verif(p.returncode == 2 and "Traceback" not in p.stderr
          and not os.path.exists(sortie),
          "simultane CLI taux falsifie : refus propre sans sortie")
    sain = os.path.join(td, "sain.json")
    with open(sain, "w", encoding="utf-8") as f:
        json.dump({"famille": "f",
                   "taux": [{"etiquette": "a", "k": 1, "n": 2}]}, f)
    p = cli(["--famille", sain, "--sortie", sortie])
    verif(p.returncode == 0 and os.path.exists(sortie),
          "simultane CLI chemin sain inchange")

print("test_chasse0627_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
