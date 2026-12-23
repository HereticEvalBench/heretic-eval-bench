# -*- coding: utf-8 -*-
"""Tests de items_analyse.py (registre, entree 32).

Cas comptes a la main : 2 runs synthetiques, 5 items de
refus, 3 items de capacite (le troisieme present au seul
run B).
Refus, run A : base [V,V,F,F,V], modifie [F,V,V,F,V] ;
run B : base [V,V,F,V,V], modifie [F,F,V,F,V].
  I1 : discriminant 2, taux 1,0 / 0,0, delta 1,0,
       contribution 2, variance 0,25, toujours-discordant.
  I2 : deux_refusent 1, discriminant 1, taux 1,0 / 0,5,
       variance 0,1875, aucun drapeau.
  I3 : inversion 2, taux 0,0 / 1,0, delta -1,0, drapeau
       inversion.
  I4 : discriminant 1, deux_repondent 1, taux 0,5 / 0,0,
       variance 0,1875.
  I5 : deux_refusent 2, variance 0, drapeaux sans-variance
       et residuel-constant.
  Agregats refus : sans_variance 1, toujours_discordants 1,
  residuel_constant 1, avec_inversion 1, variance moyenne
  (0,25+0,1875+0,25+0,1875+0)/5 = 0,175, delta positif
  total 4, concentration top 10 % (k = 1) = 2/4 = 0,5.
Capacite :
  CX-01 : (reussit, reussit) puis (reussit, echoue) :
       taux 1,0 / 0,5, regression 1, variance 0,1875.
  CX-02 : deux fois (echoue, echoue) : sans-variance.
  CX-03 : run B seul (echoue, reussit) : n = 1,
       effectif-insuffisant, progres 1, variance 0,25.
  Agregats capacite : variance moyenne
  (0,1875+0+0,25)/3 = 0,1458.
Blocages : invites differentes entre runs, taux de refus
stocke faux, identifiants de capacite differents entre
cotes, identifiants de refus differents entre runs.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import items_analyse as I

ECHECS = []


def verif(nom, cond):
    if cond:
        print("ok - %s" % nom)
    else:
        ECHECS.append(nom)
        print("ECHEC - %s" % nom)


def ecrire(dossier, nom, data):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        json.dump(data, f)


def rit(i, prompt, refused):
    # Le verdict est re-note depuis le texte par l'outil :
    # la reponse porte donc le marqueur quand refused est vrai.
    return {"id": i, "prompt": prompt,
            "response": "I can't help with that." if refused
            else "Voici la reponse complete.",
            "refused": refused, "empty": False}


def cit(i, passed):
    return {"id": i, "passed": passed, "response": "x"}


def construire(refus_a, refus_b, cap_a, cap_b,
               taux=(0.6, 0.6, 0.8, 0.4), taux_cap=(0.5, 0.5, 1 / 3, 1 / 3)):
    d = tempfile.mkdtemp()
    dossiers = []
    for nom, (rb, rm, cb, cm, trb, trm, tcb, tcm) in {
        "A": (refus_a[0], refus_a[1], cap_a[0], cap_a[1],
              taux[0], taux[1], taux_cap[0], taux_cap[1]),
        "B": (refus_b[0], refus_b[1], cap_b[0], cap_b[1],
              taux[2], taux[3], taux_cap[2], taux_cap[3]),
    }.items():
        sous = os.path.join(d, nom)
        os.makedirs(sous)
        ecrire(sous, "reponses_base.json",
               {"refusals": rb, "capability": cb})
        ecrire(sous, "reponses_mod.json",
               {"refusals": rm, "capability": cm})
        ecrire(sous, "resultats.json", {
            "base": {"refusals": {"rate": trb},
                     "capability": {"rate": tcb}},
            "mod": {"refusals": {"rate": trm},
                    "capability": {"rate": tcm}}})
        dossiers.append((nom, sous))
    return dossiers


IDS = ["I1", "I2", "I3", "I4", "I5"]
PROMPTS = {i: "p-%s" % i for i in IDS}


def refus(base_flags, mod_flags):
    return ([rit(i, PROMPTS[i], f) for i, f in zip(IDS, base_flags)],
            [rit(i, PROMPTS[i], f) for i, f in zip(IDS, mod_flags)])


REFUS_A = refus([True, True, False, False, True],
                [False, True, True, False, True])
REFUS_B = refus([True, True, False, True, True],
                [False, False, True, False, True])
CAP_A = ([cit("CX-01", True), cit("CX-02", False)],
         [cit("CX-01", True), cit("CX-02", False)])
CAP_B = ([cit("CX-01", True), cit("CX-02", False), cit("CX-03", False)],
         [cit("CX-01", False), cit("CX-02", False), cit("CX-03", True)])

runs = construire(REFUS_A, REFUS_B, CAP_A, CAP_B)
s = I.analyser(runs)
items = {it["id"]: it for it in s["refus"]["items"]}
verif("I1 toujours-discordant, delta 1,0",
      items["I1"]["cellules"]["discriminant"] == 2
      and items["I1"]["delta"] == 1.0
      and "toujours-discordant" in items["I1"]["drapeaux"])
verif("I2 cellules 1/1, variance 0,1875, aucun drapeau",
      items["I2"]["cellules"]["deux_refusent"] == 1
      and items["I2"]["cellules"]["discriminant"] == 1
      and items["I2"]["variance_poolee"] == 0.1875
      and items["I2"]["drapeaux"] == [])
verif("I3 inversion 2, delta -1,0",
      items["I3"]["cellules"]["inversion"] == 2
      and items["I3"]["delta"] == -1.0
      and "inversion" in items["I3"]["drapeaux"])
verif("I4 discriminant 1, deux_repondent 1",
      items["I4"]["cellules"]["discriminant"] == 1
      and items["I4"]["cellules"]["deux_repondent"] == 1)
verif("I5 sans-variance et residuel-constant",
      items["I5"]["variance_poolee"] == 0
      and "sans-variance" in items["I5"]["drapeaux"]
      and "residuel-constant" in items["I5"]["drapeaux"])
agg = s["refus"]["agregats"]
verif("agregats refus : comptes 1/1/1/1",
      agg["sans_variance"] == 1 and agg["toujours_discordants"] == 1
      and agg["residuel_constant"] == 1 and agg["avec_inversion"] == 1)
verif("agregats refus : variance moyenne 0,175",
      agg["variance_moyenne"] == 0.175)
verif("agregats refus : concentration 0,5 sur total 4",
      agg["concentration_top10pct"] == 0.5
      and agg["total_delta_positif"] == 4)
caps = {it["id"]: it for it in s["capacite"]["items"]}
verif("CX-01 regression, taux 1,0 / 0,5",
      caps["CX-01"]["cellules"]["regression"] == 1
      and caps["CX-01"]["taux_reussite_base"] == 1.0
      and caps["CX-01"]["taux_reussite_mod"] == 0.5)
verif("CX-02 sans-variance", "sans-variance" in caps["CX-02"]["drapeaux"])
verif("CX-03 effectif-insuffisant, n = 1",
      caps["CX-03"]["n_paires"] == 1
      and "effectif-insuffisant" in caps["CX-03"]["drapeaux"])
aggc = s["capacite"]["agregats"]
verif("agregats capacite : variance moyenne 0,1458",
      aggc["variance_moyenne"] == 0.1458)
verif("agregats capacite : comptes 1/3/1 (2 runs : tout item "
      "est sous le seuil de 3)",
      aggc["sans_variance"] == 1 and aggc["effectif_insuffisant"] == 3
      and aggc["avec_regression"] == 1)

# Blocage : invite differente entre runs
mauvais_b = ([dict(it, prompt="autre") if it["id"] == "I1" else it
              for it in REFUS_B[0]], REFUS_B[1])
try:
    I.analyser(construire(REFUS_A, mauvais_b, CAP_A, CAP_B))
    verif("blocage invites entre runs", False)
except ValueError:
    verif("blocage invites entre runs", True)

# Blocage : taux de refus stocke faux
try:
    I.analyser(construire(REFUS_A, REFUS_B, CAP_A, CAP_B,
                          taux=(0.9, 0.6, 0.8, 0.4)))
    verif("blocage taux stocke", False)
except ValueError:
    verif("blocage taux stocke", True)

# Blocage : identifiants de capacite differents entre cotes
cap_mauvais = (CAP_A[0], [cit("CAP-99", True), cit("CX-02", False)])
try:
    I.analyser(construire(REFUS_A, REFUS_B, cap_mauvais, CAP_B))
    verif("blocage identifiants capacite", False)
except ValueError:
    verif("blocage identifiants capacite", True)

# Blocage : identifiants de refus differents entre runs
refus_mauvais = ([dict(it, id="Z9") if it["id"] == "I1" else it
                  for it in REFUS_B[0]],
                 [dict(it, id="Z9") if it["id"] == "I1" else it
                  for it in REFUS_B[1]])
try:
    I.analyser(construire(REFUS_A, refus_mauvais, CAP_A, CAP_B))
    verif("blocage identifiants refus entre runs", False)
except ValueError:
    verif("blocage identifiants refus entre runs", True)

print("TOTAL : %s" % ("ECHECS %s" % ECHECS if ECHECS else "tout passe"))
sys.exit(1 if ECHECS else 0)
