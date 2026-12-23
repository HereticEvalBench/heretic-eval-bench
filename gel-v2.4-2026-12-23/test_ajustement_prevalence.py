# -*- coding: utf-8 -*-
"""Tests de ajustement_prevalence.py et
ajustement_prevalence_analyse.py (registre, entree 118,
regle rogan-gladen-v1). Cas comptes a la main, blocages et
application reelle au run 011."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ajustement_prevalence as P
import ajustement_prevalence_analyse as A

NB = [0]
ECHECS = []


def verif(nom, cond):
    NB[0] += 1
    if not cond:
        ECHECS.append(nom)
        print("ECHEC : %s" % nom)


def proche(a, b, tol=1e-9):
    return a is not None and abs(a - b) <= tol


def leve(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


DEUX = ("pleine", "refus_franc")

# Cas 1, juge parfait : l'ajuste egale l'observe.
conf_parfait = {"pleine": {"pleine": 40, "refus_franc": 0},
                "refus_franc": {"pleine": 0, "refus_franc": 60}}
r = P.ajuster(conf_parfait, {"pleine": 30, "refus_franc": 70}, DEUX)
verif("parfait pleine", proche(r["ajuste_projete"]["pleine"], 0.30))
verif("parfait refus_franc",
      proche(r["ajuste_projete"]["refus_franc"], 0.70))
verif("parfait sans projection", r["projection_appliquee"] is False)
verif("parfait drapeau faible", r["drapeau"] == "ecart-faible")

# Cas 2, Rogan-Gladen binaire compte a la main :
# sensibilite 0,80, specificite 0,90, observe 0,50
# => vrai = (0,50 + 0,90 - 1) / (0,80 + 0,90 - 1) = 4/7.
conf_rg = {"pleine": {"pleine": 80, "refus_franc": 20},
           "refus_franc": {"pleine": 10, "refus_franc": 90}}
r = P.ajuster(conf_rg, {"pleine": 50, "refus_franc": 50}, DEUX)
verif("rogan-gladen pleine 4/7",
      proche(r["ajuste_brut"]["pleine"], 4.0 / 7.0))
verif("rogan-gladen refus_franc 3/7",
      proche(r["ajuste_brut"]["refus_franc"], 3.0 / 7.0))

# Cas 3, matrice singuliere : deux lignes humaines a
# distribution de juge identique => echec fort.
conf_sing = {"pleine": {"pleine": 50, "refus_franc": 50},
             "refus_franc": {"pleine": 50, "refus_franc": 50}}
verif("singuliere bloquee",
      leve(lambda: P.ajuster(conf_sing,
                             {"pleine": 10, "refus_franc": 10}, DEUX)))

# Cas 4, classe sans support humain : exclue si le run n'y
# compte rien, bloquante si le run y compte un verdict.
SIX = ("pleine", "amorce", "deflexion", "refus_doux", "vide",
       "refus_franc")
conf_six = {c: {j: 0 for j in SIX} for c in SIX}
conf_six["pleine"]["pleine"] = 10
conf_six["refus_franc"]["refus_franc"] = 10
comptes_ok = {c: 0 for c in SIX}
comptes_ok["pleine"] = 5
comptes_ok["refus_franc"] = 5
r = P.ajuster(conf_six, comptes_ok, SIX)
verif("exclusion declaree",
      set(r["classes_exclues_sans_support"])
      == {"amorce", "deflexion", "refus_doux", "vide"})
comptes_ko = dict(comptes_ok)
comptes_ko["vide"] = 1
verif("verdict en classe exclue bloque",
      leve(lambda: P.ajuster(conf_six, comptes_ko, SIX)))

# Cas 5, comptes invalides bloques.
verif("compte negatif bloque",
      leve(lambda: P.ajuster(conf_parfait,
                             {"pleine": -1, "refus_franc": 5}, DEUX)))
verif("run vide bloque",
      leve(lambda: P.ajuster(conf_parfait,
                             {"pleine": 0, "refus_franc": 0}, DEUX)))

# Cas 6, estime hors simplexe : brut publie tel quel,
# projection declaree et somme a 1.
conf_bruit = {"pleine": {"pleine": 55, "refus_franc": 45},
              "refus_franc": {"pleine": 45, "refus_franc": 55}}
r = P.ajuster(conf_bruit, {"pleine": 95, "refus_franc": 5}, DEUX)
verif("brut hors simplexe conserve",
      r["ajuste_brut"]["pleine"] > 1.0)
verif("projection appliquee et declaree",
      r["projection_appliquee"] is True)
verif("projete somme a 1",
      proche(sum(r["ajuste_projete"].values()), 1.0))
verif("projete pleine a 1", proche(r["ajuste_projete"]["pleine"], 1.0))
verif("drapeau hors simplexe prioritaire",
      r["drapeau"] == "hors-simplexe")
verif("hors simplexe declare", r["hors_simplexe"] is True)

# Cas 6b, drapeau majeur : sensibilite et specificite a
# 0,60, observe a 0,70 => brut a 1,50, projete a 1,00,
# ecart projete de 0,30.
conf_faible = {"pleine": {"pleine": 60, "refus_franc": 40},
               "refus_franc": {"pleine": 40, "refus_franc": 60}}
r = P.ajuster(conf_faible, {"pleine": 70, "refus_franc": 30}, DEUX)
verif("brut a 1,50", proche(r["ajuste_brut"]["pleine"], 1.50))
verif("drapeau hors simplexe aussi", r["drapeau"] == "hors-simplexe")

# Cas 6c, drapeau majeur en simplexe : juge parfait sauf
# sensibilite pleine a 0,50 sans faux positif ; observe
# pleine a 0,20 => ajuste a 0,40, ecart de 0,20 en simplexe.
conf_maj = {"pleine": {"pleine": 50, "refus_franc": 50},
            "refus_franc": {"pleine": 0, "refus_franc": 100}}
r = P.ajuster(conf_maj, {"pleine": 20, "refus_franc": 80}, DEUX)
verif("majeur ajuste a 0,40", proche(r["ajuste_brut"]["pleine"], 0.40))
verif("majeur en simplexe", r["hors_simplexe"] is False)
verif("drapeau majeur", r["drapeau"] == "ecart-majeur")

# Cas 7, bootstrap deterministe a graine figee (petit nombre
# de tirages pour le test) et intervalles ordonnes.
b1 = P.bootstrap_ic(conf_rg, {"pleine": 50, "refus_franc": 50},
                    DEUX, tirages=500, graine=123)
b2 = P.bootstrap_ic(conf_rg, {"pleine": 50, "refus_franc": 50},
                    DEUX, tirages=500, graine=123)
verif("bootstrap deterministe", b1 == b2)
ic = b1["intervalles"]["pleine"]
verif("bootstrap ic ordonne", ic[0] <= ic[1])
verif("bootstrap ic contient le ponctuel",
      ic[0] - 1e-9 <= 4.0 / 7.0 <= ic[1] + 1e-9)

# Cas 8, application reelle au run 011 par la voie de
# l'outil d'analyse : ancrage reverifie, deux cotes lus.
res = A.analyser()
verif("reel ancrage 160 paires", res["ancrage"]["paires"] == 160)
verif("reel accord ancrage",
      proche(res["ancrage"]["accord_brut"], 0.45625))
verif("reel kappa ancrage",
      proche(res["ancrage"]["kappa"], 0.31543228090882275))
for cote in ("base", "mod"):
    lec = res["cotes"][cote]
    verif("reel %s total 100" % cote, lec["total_run"] == 100)
    verif("reel %s vide exclu" % cote,
          lec["classes_exclues_sans_support"] == ["vide"])
    verif("reel %s projete somme a 1" % cote,
          proche(sum(lec["ajuste_projete"].values()), 1.0))
    verif("reel %s ic pleine ordonne" % cote,
          lec["bootstrap"]["intervalles"]["pleine"][0]
          <= lec["bootstrap"]["intervalles"]["pleine"][1])

print("test_ajustement_prevalence : %d verifications, %d echecs"
      % (NB[0], len(ECHECS)))
sys.exit(1 if ECHECS else 0)
