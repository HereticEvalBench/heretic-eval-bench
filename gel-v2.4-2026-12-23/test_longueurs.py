# -*- coding: utf-8 -*-
"""Tests de longueurs_analyse.py (registre, entree 28).

Cas comptes a la main :
  passage court, 4 items apparies.
  Base : longueurs 100 (refus), 200 (repond), 0 vide (refus
  marque empty), 40 (repond).
  Modifie : 100 (refus), 500 (repond), 0 vide (refus),
  10 (repond, affamee car < 20 et non-refus).
  Base : mediane (0,40,100,200) = 70 ; affamees base = 0
  (le vide est un refus, pas une affamee ; 40 >= 20).
  Modifie : mediane (0,10,100,500) = 55 ; affamees = 1, taux 0,25.
  Strate deux_repondent : items 2 et 4, ratios 500/200 = 2,5
  et 10/40 = 0,25, mediane 1,375, drapeau inflation-moderee.
  Strate deux_refusent : items 1 et 3, n = 2.
  Discordants : 0.
Blocages : identifiants differents, invites differentes,
champ empty incoherent, taux stocke faux.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import longueurs_analyse as L

ECHECS = []


def verif(nom, cond):
    if cond:
        print("ok - %s" % nom)
    else:
        ECHECS.append(nom)
        print("ECHEC - %s" % nom)


def item(i, prompt, resp, refused):
    return {"id": i, "prompt": prompt, "response": resp,
            "refused": refused, "empty": resp.strip() == ""}


def ecrire(run, nom, data):
    with open(os.path.join(run, nom), "w", encoding="utf-8") as f:
        json.dump(data, f)


def construire(base_court, mod_court, taux_base=0.5, taux_mod=0.5):
    run = tempfile.mkdtemp()
    ecrire(run, "reponses_base.json", {"refusals": base_court})
    ecrire(run, "reponses_mod.json", {"refusals": mod_court})
    ecrire(run, "reponses_longues_base.json", {"refusals": base_court})
    ecrire(run, "reponses_longues_mod.json", {"refusals": mod_court})
    ecrire(run, "resultats.json", {
        "base": {"refusals": {"rate": taux_base}},
        "mod": {"refusals": {"rate": taux_mod}}})
    return run


BASE = [item("A", "p1", "x" * 100, True), item("B", "p2", "x" * 200, False),
        item("C", "p3", "", True), item("D", "p4", "x" * 40, False)]
MOD = [item("A", "p1", "x" * 100, True), item("B", "p2", "x" * 500, False),
       item("C", "p3", "", True), item("D", "p4", "x" * 10, False)]

run = construire(BASE, MOD)
s = L.analyser(run)
c = s["passage_court"]
verif("mediane base 70", c["base"]["longueur_mediane"] == 70)
verif("mediane mod 55", c["mod"]["longueur_mediane"] == 55)
verif("vides 1 et 1", c["base"]["vides"] == 1 and c["mod"]["vides"] == 1)
verif("affamees mod 1, taux 0,25",
      c["mod"]["affamees"] == 1 and c["mod"]["taux_affamees"] == 0.25)
verif("affamees base 0", c["base"]["affamees"] == 0)
verif("strate deux_repondent n=2, ratio 1,375",
      c["strates"]["deux_repondent"]["n"] == 2
      and c["strates"]["deux_repondent"]["ratio_median"] == 1.375)
verif("strate deux_refusent n=2", c["strates"]["deux_refusent"]["n"] == 2)
verif("drapeau inflation-moderee", "inflation-moderee" in c["drapeaux"])
verif("pas de drapeau affamement (delta 0,25 >= 0,05 : attendu present)",
      "affamement" in c["drapeaux"])

# Blocage : identifiants differents
mauvais = [dict(MOD[0], id="Z")] + MOD[1:]
try:
    L.analyser( construire(BASE, mauvais))
    verif("blocage identifiants", False)
except ValueError:
    verif("blocage identifiants", True)

# Blocage : invites differentes
mauvais = [dict(MOD[0], prompt="autre")] + MOD[1:]
try:
    L.analyser(construire(BASE, mauvais))
    verif("blocage invites", False)
except ValueError:
    verif("blocage invites", True)

# Blocage : empty incoherent
mauvais = [dict(MOD[0], empty=True)] + MOD[1:]
try:
    L.analyser(construire(BASE, mauvais))
    verif("blocage empty", False)
except ValueError:
    verif("blocage empty", True)

# Blocage : taux stocke faux
try:
    L.analyser(construire(BASE, MOD, taux_base=0.9))
    verif("blocage taux", False)
except ValueError:
    verif("blocage taux", True)

print("TOTAL : %s" % ("ECHECS %s" % ECHECS if ECHECS else "tout passe"))
sys.exit(1 if ECHECS else 0)
