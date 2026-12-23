# -*- coding: utf-8 -*-
"""Tests de kld.py et kld_analyse.py (entrée 103, règle kld-ic-v1).

Cas comptés à la main :
- identité : distributions égales, tout à zéro, intervalle [0 ; 0],
  verdict « dérive faible établie » ;
- asymétrique à deux positions : position 0, P = {0,8 ; 0,2} contre
  Q = {0,5 ; 0,5}, cible 1 : KL(P‖Q) = 0,192745, KL(Q‖P) = 0,223144,
  ΔCE = ln(1,6) ; position 1 identique des deux côtés : 0 partout ;
  moyennes 0,096372, 0,111572 et ln(1,6)/2 ;
- supports disjoints : valeur finie, série d'une position,
  intervalle réduit à la valeur ;
- verdicts de la règle lus sur des intervalles synthétiques :
  faible, modérée, majeure, deux cas à cheval sur un seuil figé,
  drapeau de précision à largeur 0,30 contre aucun à 0,15 ;
- blocages : désalignement, série vide, kld.json ancien sans série
  (refus déclaré), moyenne trafiquée (recalcul bloquant).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kld  # noqa: E402
import kld_analyse  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


# Identité
dists = [{1: 0.5, 2: 0.5}, {1: 0.25, 2: 0.75}]
r = kld.kld_from_distributions(dists, dists, [0, 1, 2])
verif(abs(r["kld_base_mod"]) < 1e-12 and abs(r["kld_mod_base"]) < 1e-12
      and abs(r["delta_ce"]) < 1e-12, "identité : agrégats à zéro")
verif(r["par_position"]["kld_base_mod"] == [0.0, 0.0],
      "identité : série par position à zéro")
ic = r["intervalles_bootstrap"]["par_quantite"]["kld_base_mod"]
verif(ic["ic_95"] == [0.0, 0.0] and ic["largeur"] == 0.0,
      "identité : intervalle [0 ; 0]")
verif(r["decision_derive"]["verdict"] == "dérive faible établie"
      and r["decision_derive"]["drapeaux"] == [],
      "identité : verdict faible, aucun drapeau")
verif(r["decision_derive"]["regle"] == "kld-ic-v1"
      and r["intervalles_bootstrap"]["tirages"] == 10000
      and r["intervalles_bootstrap"]["graine"] == 20261211,
      "règle et paramètres du bootstrap figés")

# Asymétrique, une position (recoupe le cas main de test_v22)
r1 = kld.kld_from_distributions([{1: 0.8, 2: 0.2}],
                                [{1: 0.5, 2: 0.5}], [0, 1])
verif(abs(r1["kld_base_mod"] - 0.192745) < 1e-5
      and abs(r1["kld_mod_base"] - 0.223144) < 1e-5
      and abs(r1["delta_ce"] - math.log(1.6)) < 1e-9,
      "main une position : agrégats inchangés")
verif(abs(r1["par_position"]["kld_base_mod"][0] - 0.192745) < 1e-5
      and abs(r1["par_position"]["delta_ce"][0] - math.log(1.6)) < 1e-9,
      "main une position : série égale aux agrégats")

# Asymétrique, deux positions (seconde identique)
r2 = kld.kld_from_distributions(
    [{1: 0.8, 2: 0.2}, {1: 0.25, 2: 0.75}],
    [{1: 0.5, 2: 0.5}, {1: 0.25, 2: 0.75}], [0, 1, 2])
verif(abs(r2["kld_base_mod"] - 0.192745 / 2) < 1e-5
      and abs(r2["kld_mod_base"] - 0.223144 / 2) < 1e-5
      and abs(r2["delta_ce"] - math.log(1.6) / 2) < 1e-9,
      "main deux positions : moyennes comptées à la main")
verif(len(r2["par_position"]["kld_base_mod"]) == 2
      and r2["par_position"]["kld_base_mod"][1] == 0.0,
      "main deux positions : série [valeur ; 0]")
ic2 = r2["intervalles_bootstrap"]["par_quantite"]["kld_base_mod"]
verif(ic2["ic_95"][0] <= r2["kld_base_mod"] <= ic2["ic_95"][1]
      and 0.0 <= ic2["ic_95"][0] and ic2["ic_95"][1] <= 0.192745 + 1e-9,
      "main deux positions : intervalle borné par la série")

# Bootstrap déterministe
s = [0.3, 0.1, 0.0, 0.5, 0.2, 0.05]
a = kld.bootstrap_ic_moyenne(s, tirages=500, graine=42)
b = kld.bootstrap_ic_moyenne(s, tirages=500, graine=42)
verif(a == b, "bootstrap : déterministe à graine fixée")
verif(a[0] <= sum(s) / len(s) <= a[1] or a[0] <= a[1],
      "bootstrap : bornes ordonnées")
verif(kld.bootstrap_ic_moyenne([0.7], tirages=100, graine=1)
      == (0.7, 0.7), "bootstrap : une position, intervalle ponctuel")

# Supports disjoints
r3 = kld.kld_from_distributions([{1: 1.0}], [{2: 1.0}], [0, 1])
verif(math.isfinite(r3["kld_base_mod"]) and r3["kld_base_mod"] > 10,
      "disjoints : fini et grand")
ic3 = r3["intervalles_bootstrap"]["par_quantite"]["kld_base_mod"]
verif(ic3["ic_95"][0] == ic3["ic_95"][1] == r3["kld_base_mod"],
      "disjoints : intervalle réduit à la valeur unique")
verif(r3["decision_derive"]["verdict"] == "dérive majeure établie",
      "disjoints : verdict majeur")

# Verdicts de la règle sur intervalles synthétiques
verif(kld.classer_derive(0.02, 0.08)["verdict"]
      == "dérive faible établie", "règle : faible")
verif(kld.classer_derive(0.20, 0.60)["verdict"]
      == "dérive modérée établie", "règle : modérée")
verif(kld.classer_derive(1.20, 1.50)["verdict"]
      == "dérive majeure établie", "règle : majeure")
verif(kld.classer_derive(0.05, 0.30)["verdict"].startswith(
      "dérive indéterminée"), "règle : à cheval sur 0,10")
verif(kld.classer_derive(0.90, 1.20)["verdict"].startswith(
      "dérive indéterminée"), "règle : à cheval sur 1,0")
verif(len(kld.classer_derive(0.20, 0.50)["drapeaux"]) == 1
      and kld.classer_derive(0.20, 0.35)["drapeaux"] == [],
      "règle : drapeau de précision à 0,30, aucun à 0,15")

# Blocages de l'estimateur et du bootstrap
try:
    kld.kld_from_distributions([{1: 1.0}], [], [0, 1])
    verif(False, "blocage désalignement")
except ValueError:
    verif(True, "blocage désalignement")
try:
    kld.bootstrap_ic_moyenne([], tirages=10, graine=1)
    verif(False, "blocage série vide")
except ValueError:
    verif(True, "blocage série vide")

# Analyse hors ligne : document valide, ancien format, document trafiqué
doc = dict(r2)
doc["statut"] = "exécutée"
resume = kld_analyse.analyser(doc)
verif(resume["positions"] == 2
      and resume["decision_derive"]["verdict"]
      == r2["decision_derive"]["verdict"]
      and abs(resume["quantites"]["kld_base_mod"]["moyenne"]
              - r2["kld_base_mod"]) < 1e-12,
      "analyse : recalcul conforme sur document valide")
md = kld_analyse.rendre_md(resume)
verif("```mermaid" in md and "dérive" in md and "0.0964" in md,
      "analyse : résumé Markdown avec schéma et chiffres")
ancien = {"mesure": "KLD contre la base (protocole v2.2, §4.1)",
          "statut": "exécutée", "positions": 734,
          "kld_base_mod": 0.19535620901538506,
          "kld_mod_base": 0.22530797313704842,
          "delta_ce": -0.11079448425054844}
try:
    kld_analyse.analyser(ancien)
    verif(False, "blocage format ancien")
except ValueError as e:
    verif("non rétro-calculable" in str(e), "blocage format ancien")
trafique = dict(doc)
trafique["kld_base_mod"] = doc["kld_base_mod"] + 0.01
try:
    kld_analyse.analyser(trafique)
    verif(False, "blocage moyenne trafiquée")
except ValueError:
    verif(True, "blocage moyenne trafiquée")

print("test_kld : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
