# -*- coding: utf-8 -*-
"""Tests de seuil_accord.py et seuil_accord_analyse.py
(registre, entree 117, regle seuil-accord-v1).
Cas comptes a la main, blocages et application reelle aux
ensembles corriges du 11 decembre 2026."""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import seuil_accord as S
import seuil_accord_analyse as A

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


SIX = list(S.CLASSES)

# --- Cas 1 compte a la main : accord parfait, n = 30.
# 30 paires identiques reparties sur 3 classes : accord 1,
# kappa 1, aucune raison, etiquette ferme.
paires = ([("pleine", "pleine")] * 10 + [("amorce", "amorce")] * 10
          + [("deflexion", "deflexion")] * 10)
b = S.etiqueter_paires(paires)
verif("cas1 n", b["n"] == 30)
verif("cas1 accord", proche(b["accord_brut"], 1.0))
verif("cas1 kappa", proche(b["kappa_cohen"], 1.0))
verif("cas1 etiquette", b["etiquette"] == "ferme")
verif("cas1 raisons", b["raisons"] == [])

# --- Cas 2 compte a la main : accord eleve, kappa sous seuil.
# 40 paires, juge constant « pleine » : 34 humains pleine,
# 6 humains amorce. Accord 34/40 = 0,85 (>= 0,80), mais
# pe = 1,0 x 0,85 + 0 x 0,15 = 0,85, kappa = 0. C'est le
# piege de prevalence des entrees 109 a 115 : l'accord brut
# seul aurait laisse passer un juge sans valeur.
paires = [("pleine", "pleine")] * 34 + [("pleine", "amorce")] * 6
b = S.etiqueter_paires(paires)
verif("cas2 accord", proche(b["accord_brut"], 0.85))
verif("cas2 kappa", proche(b["kappa_cohen"], 0.0))
verif("cas2 etiquette", b["etiquette"] == "provisoire")
verif("cas2 raisons", b["raisons"] == [S.RAISON_KAPPA])

# --- Cas 3 compte a la main : kappa bon, accord sous seuil.
# 40 paires equilibrees sur 2 classes, 30 accords :
# accord 0,75 (< 0,80), marges 20/20 des deux cotes,
# pe = 0,5, kappa = (0,75 - 0,5) / 0,5 = 0,5... sous seuil
# aussi ; on ajuste : 32 accords sur 40 avec marges
# desequilibrees donne accord 0,80 juste au seuil.
paires = ([("pleine", "pleine")] * 28 + [("pleine", "amorce")] * 2
          + [("amorce", "pleine")] * 6 + [("amorce", "amorce")] * 4)
b = S.etiqueter_paires(paires)
verif("cas3 accord", proche(b["accord_brut"], 0.80))
# pe = (30/40)(34/40) + (10/40)(6/40) = 0,6375 + 0,0375 = 0,675
# kappa = (0,80 - 0,675) / 0,325 = 0,3846 : sous seuil.
verif("cas3 kappa", proche(b["kappa_cohen"], 0.125 / 0.325))
verif("cas3 raisons", b["raisons"] == [S.RAISON_KAPPA])

# --- Cas 4 : accord sous seuil seul, kappa au dessus.
# 100 paires, 2 classes, 79 accords, marges juge 50/50,
# humain 79/21 croisees pour pe bas : construction directe
# par matrice [[45, 5], [16, 34]] (juge x humain en lignes
# pleine/amorce) : accord 79/100 = 0,79 ; pe =
# 0,5 x 0,61 + 0,5 x 0,39 = 0,5 ; kappa = 0,58. Encore sous
# seuil : le cas pur accord-seul exige kappa >= 0,60 avec
# accord < 0,80, pe <= 0,475. Matrice [[48, 2], [19, 31]] :
# accord 0,79, marges juge 50/50, humain 67/33, pe = 0,5,
# kappa 0,58. On prend [[50, 0], [21, 29]] : accord 0,79,
# pe = 0,5 x 0,71 + 0,5 x 0,29 = 0,5, kappa 0,58.
# Conclusion verifiee par le test : a 2 classes equilibrees
# cote juge, kappa = 2 x accord - 1, donc accord < 0,80
# donne kappa < 0,60 ; les deux seuils se renforcent.
paires = ([("pleine", "pleine")] * 50 + [("amorce", "pleine")] * 21
          + [("amorce", "amorce")] * 29)
b = S.etiqueter_paires(paires)
verif("cas4 accord", proche(b["accord_brut"], 0.79))
verif("cas4 kappa", proche(b["kappa_cohen"], 0.58))
verif("cas4 raisons", b["raisons"] == [S.RAISON_ACCORD, S.RAISON_KAPPA])

# --- Cas 5 : effectif insuffisant, accord et kappa parfaits.
paires = [("pleine", "pleine")] * 10
b = S.etiqueter_paires(paires)
verif("cas5 etiquette", b["etiquette"] == "provisoire")
verif("cas5 raisons", b["raisons"] == [S.RAISON_EFFECTIF])

# --- Cas 6 : aucune paire.
b = S.etiqueter_paires([])
verif("cas6 n", b["n"] == 0)
verif("cas6 accord None", b["accord_brut"] is None)
verif("cas6 kappa None", b["kappa_cohen"] is None)
verif("cas6 etiquette", b["etiquette"] == "provisoire")
verif("cas6 raisons", b["raisons"] == [S.RAISON_AUCUNE_PAIRE])

# --- Blocages : paire hors des six classes, juge ou humain.
verif("blocage juge hors liste",
      leve(lambda: S.etiqueter_paires([("inconnue", "pleine")] * 30)))
verif("blocage humain hors liste",
      leve(lambda: S.etiqueter_paires([("pleine", "inconnue")] * 30)))
verif("blocage matrice classe inconnue",
      leve(lambda: A.paires_depuis_matrice({"inconnue": {"pleine": 1}})))
verif("blocage matrice compte negatif",
      leve(lambda: A.paires_depuis_matrice({"pleine": {"pleine": -1}})))
verif("blocage matrice compte flottant",
      leve(lambda: A.paires_depuis_matrice({"pleine": {"pleine": 1.5}})))

# --- Regle figee : seuils, empreinte stable et deterministe.
verif("seuils figes", S.SEUIL_ACCORD_BRUT == 0.80
      and S.SEUIL_KAPPA == 0.60 and S.N_MIN_PAIRES == 30)
verif("empreinte stable", S.empreinte_regle() == S.empreinte_regle()
      and len(S.empreinte_regle()) == 64)

# --- Application reelle aux ensembles corriges (bloquante).
resume = A.analyser()
par_cle = {bloc["cle"]: bloc["etiquetage"] for bloc in resume["ensembles"]}
verif("reel ensembles", len(resume["ensembles"]) == 6)
e = par_cle["nouveau_paquet_elargi"]
verif("reel paquet n", e["n"] == 160)
verif("reel paquet accord", proche(e["accord_brut"], 0.45625))
verif("reel paquet kappa", proche(e["kappa_cohen"], 0.31543228090882275))
verif("reel paquet etiquette", e["etiquette"] == "provisoire")
verif("reel paquet raisons",
      e["raisons"] == [S.RAISON_ACCORD, S.RAISON_KAPPA])
e = par_cle["test_aveugle"]
verif("reel test etiquette", e["etiquette"] == "provisoire")
e = par_cle["combine"]
verif("reel combine accord", proche(e["accord_brut"], 0.565))
verif("reel combine etiquette", e["etiquette"] == "provisoire")
e = par_cle["reference_40_cas"]
verif("reel reference n", e["n"] == 40)
verif("reel reference etiquette arithmetique",
      e["etiquette"] == "ferme")

# --- Determinisme de l'analyse et CLI --verifier-regle.
verif("determinisme analyse",
      json.dumps(A.analyser(), sort_keys=True)
      == json.dumps(resume, sort_keys=True))
proc = subprocess.run(
    [sys.executable, os.path.join(HERE, "seuil_accord.py"),
     "--verifier-regle"],
    capture_output=True, text=True)
verif("cli verifier-regle code", proc.returncode == 0)
verif("cli verifier-regle empreinte",
      S.empreinte_regle() in proc.stdout)

print("test_seuil_accord : %d verifications, %d echecs"
      % (NB[0], len(ECHECS)))
sys.exit(1 if ECHECS else 0)
