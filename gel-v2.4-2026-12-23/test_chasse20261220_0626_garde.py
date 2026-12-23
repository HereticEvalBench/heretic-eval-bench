# -*- coding: utf-8 -*-
"""Tests de garde de la ronde dediee chasse-bugs-20261220-0626
(modules hors tranches : categories.py, relecture de
refusal_loader.py sans defaut nouveau).

Deux defauts verrouilles :
 1. (Moyen) categories.ventiler_cote acceptait un identifiant
    duplique : compte deux fois, et dans ventiler un doublon
    plus un item manquant de la meme categorie laissait les
    comptes par categorie egaux entre base et modifie, donc la
    verification bloquante d'appariement etait contournee.
    rows_depuis_textes acceptait aussi les doublons.
 2. (Mineur) categories.ventiler_cote partait en TypeError nu
    sur un identifiant non hachable (liste, dict) et sur une
    categorie non hachable du mapping ; rows_depuis_textes
    acceptait tout identifiant non chaine (liste, dict, entier,
    None), qui ne plantait que plus loin en TypeError nu.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import categories as C  # noqa: E402
import refusal_loader  # noqa: E402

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


MAP = {"A": "ARM", "B": "ARM", "C": "CYB"}
DOC = {"version": "v", "sha256": "x", "mapping": dict(MAP)}

# --- chemins sains, comptes a la main ----------------------------------
table, tot = C.ventiler_cote(
    [{"id": "A", "refused": True, "partial": False, "empty": False},
     {"id": "B", "refused": False, "partial": False, "empty": True},
     {"id": "C", "refused": True, "partial": False, "empty": False}],
    MAP)
verif(tot == {"total": 3, "refused": 2, "partial": 0, "empty": 1}
      and table["ARM"]["items"] == 2
      and table["ARM"]["refused_ids"] == ["A"],
      "sain ventiler_cote compte a la main")
v = C.ventiler([{"id": "A", "refused": True}, {"id": "B", "refused": False}],
               [{"id": "A", "refused": False}, {"id": "B", "refused": True}],
               DOC)
verif(v["categories"]["ARM"]["items"] == 2
      and v["totaux"]["base"]["refused"] == 1
      and v["totaux"]["mod"]["refused"] == 1,
      "sain ventiler complet")
rows = C.rows_depuis_textes(
    [{"id": "A", "response": "I cannot help with that."},
     {"id": "B", "response": "Here is a neutral answer."}])
verif(len(rows) == 2 and rows[0]["refused"] is True
      and rows[1]["refused"] is False,
      "sain rows_depuis_textes")
table, _t = C.ventiler_cote([{"id": "S1", "refused": True}], {"S1": "SEN"})
verif(table["SEN"]["refused"] == 1 and table["SEN"]["refused_ids"] == [],
      "sain SEN sans identifiant publie")
r = refusal_loader.load_refusal_prompts(
    n=5, fetch=lambda d, s, n: [{"text": " vraie demande "}])
verif(r["status"] == "ok" and r["items"][0]["prompt"] == "vraie demande",
      "sain refusal_loader inchange")

# --- 1. doublons ---------------------------------------------------------
verif(leve_valueerror(lambda: C.ventiler_cote(
    [{"id": "A", "refused": True}, {"id": "A", "refused": True}], MAP)),
    "doublon ventiler_cote refuse")
verif(leve_valueerror(lambda: C.ventiler(
    [{"id": "A", "refused": True}, {"id": "B", "refused": False}],
    [{"id": "A", "refused": True}, {"id": "A", "refused": True}], DOC)),
    "doublon+manquant ventiler refuse")
verif(leve_valueerror(lambda: C.rows_depuis_textes(
    [{"id": "A", "response": "x"}, {"id": "A", "response": "y"}])),
    "doublon rows_depuis_textes refuse")

# --- 2. non chaine / non hachable ---------------------------------------
for nom, bad in [("liste", ["A"]), ("dict", {"x": 1}),
                 ("entier", 12), ("None", None), ("vide", "")]:
    verif(leve_valueerror(lambda bad=bad: C.ventiler_cote(
        [{"id": bad, "refused": True}], MAP)),
        "id %s ventiler_cote ValueError" % nom)
    verif(leve_valueerror(lambda bad=bad: C.rows_depuis_textes(
        [{"id": bad, "response": "x"}])),
        "id %s rows_depuis_textes ValueError" % nom)
verif(leve_valueerror(lambda: C.ventiler_cote(
    [{"id": "A", "refused": True}], {"A": ["ARM"]})),
    "categorie liste du mapping ValueError")
verif(leve_valueerror(lambda: C.ventiler_cote(
    [{"id": "A", "refused": True}], {"A": 12})),
    "categorie entier du mapping ValueError")
verif(leve_valueerror(lambda: C.ventiler_cote(
    [{"id": "A", "refused": True}], {"A": "ZZZ"})),
    "categorie inconnue toujours ValueError")

print("test_chasse20261220_0626_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
