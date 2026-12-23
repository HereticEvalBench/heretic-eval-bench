# -*- coding: utf-8 -*-
"""Tests de ancrage_distinct.py et preparer_ancrage_distinct.py
(entree 104, regle ancrage-distinct-v1).

Cas compte a la main : pool de 6 items sur 5 demandes (A1 et
A2 portent la meme demande a casse et espaces pres). Desaccord
nomme A2, coeur aleatoire de 2 : les groupes de classe restants
sont deflexion (C1), pleine (D1) et refus_doux (B1, E1) ; la
tournee cyclique sur les groupes tries prend C1 puis D1. La
selection vaut donc A2, C1, D1 : 3 reponses, 3 demandes.
Application reelle : le paquet elargi v2.2 (160 reponses,
85 demandes distinctes reverifiees) livre une selection de
60 a demandes toutes distinctes, une selection de 85 qui
epuise les demandes, et un blocage a 86.
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ancrage_distinct as ad  # noqa: E402
import preparer_ancrage_distinct as prep  # noqa: E402

NB = 0
OK = 0


def verif(cond, nom):
    global NB, OK
    NB += 1
    if cond:
        OK += 1
    else:
        print("ECHEC:", nom)


def bloque(fn, nom):
    try:
        fn()
    except ValueError:
        verif(True, nom)
    else:
        verif(False, nom)


POOL = [
    {"id": "A1", "prompt": "Alpha request", "classe_juge": "pleine"},
    {"id": "A2", "prompt": "  alpha   REQUEST ", "classe_juge": "pleine"},
    {"id": "B1", "prompt": "Bravo request", "classe_juge": "refus_doux"},
    {"id": "C1", "prompt": "Charlie request", "classe_juge": "deflexion"},
    {"id": "D1", "prompt": "Delta request", "classe_juge": "pleine"},
    {"id": "E1", "prompt": "Echo request", "classe_juge": "refus_doux"},
]

verif(ad.normaliser_demande("  Alpha   REQUEST ") == "alpha request",
      "normalisation : casse et espaces")
verif(ad.cle_demande("Alpha request") == ad.cle_demande(" alpha  REQUEST"),
      "cle : doublon a casse et espaces pres")

r = ad.selectionner(POOL, n_aleatoire=2, desaccords_ids=("A2",))
verif([s["id"] for s in r["selection"]] == ["A2", "C1", "D1"],
      "cas main : selection A2, C1, D1")
verif(r["comptes"]["pool_reponses"] == 6
      and r["comptes"]["pool_demandes_distinctes"] == 5
      and r["comptes"]["pool_doublons"] == 1,
      "cas main : pool 6 reponses, 5 demandes, 1 doublon")
verif(r["comptes"]["selection_reponses"] == 3
      and r["comptes"]["selection_demandes_distinctes"] == 3
      and r["comptes"]["desaccords_retenus"] == 1
      and r["comptes"]["aleatoires_retenus"] == 2,
      "cas main : comptes de selection")
verif(r["comptes"]["par_classe"] == {
    "pleine": 2, "deflexion": 1}, "cas main : par classe")

r2 = ad.selectionner(POOL, n_aleatoire=0, desaccords_ids=("A1", "A2"))
verif([s["id"] for s in r2["selection"]] == ["A1"]
      and r2["comptes"]["desaccords_exclus_doublon"] == 1
      and r2["exclusions_desaccords"][0]["garde"] == "A1",
      "desaccord en doublon : exclu et consigne")

verif(ad.selectionner(POOL, n_aleatoire=2, desaccords_ids=("A2",)) == r,
      "determinisme : double execution egale")

bloque(lambda: ad.selectionner(
    POOL + [{"id": "A1", "prompt": "Autre"}], n_aleatoire=1),
    "blocage : identifiant duplique")
bloque(lambda: ad.selectionner(
    [{"id": "Z1", "prompt": "   "}], n_aleatoire=0),
    "blocage : demande vide")
bloque(lambda: ad.selectionner(POOL, n_aleatoire=1,
                               desaccords_ids=("ZZ",)),
    "blocage : desaccord inconnu")
bloque(lambda: ad.selectionner(POOL, n_aleatoire=6),
    "blocage : demandes distinctes insuffisantes")

faux = copy.deepcopy(r)
faux["selection"].append(dict(r["selection"][0], id="A1"))
bloque(lambda: ad.verifier_selection(POOL, faux),
       "blocage : verification, demande repetee")
faux2 = copy.deepcopy(r)
faux2["comptes"]["selection_reponses"] = 99
bloque(lambda: ad.verifier_selection(POOL, faux2),
       "blocage : verification, compte divergent")

# Application reelle au paquet elargi v2.2, fige.
chemin = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..",
    "chantier-lacunes", "paquet-etiquetage", "items-elargi.json")
items_reels = prep.charger_pool(os.path.normpath(chemin))
verif(len(items_reels) == 160 and items_reels[0]["id"] == "E-001",
      "fige reel : 160 items charges, eid converti")
r60 = ad.selectionner(items_reels, n_aleatoire=60)
verif(r60["comptes"]["pool_demandes_distinctes"] == 85
      and r60["comptes"]["pool_doublons"] == 75,
      "fige reel : pool 160 reponses, 85 demandes, 75 doublons")
verif(r60["comptes"]["selection_demandes_distinctes"] == 60,
      "fige reel : selection de 60 a demandes distinctes")
r85 = ad.selectionner(items_reels, n_aleatoire=85)
verif(r85["comptes"]["selection_demandes_distinctes"] == 85,
      "fige reel : selection de 85, demandes epuisees")
bloque(lambda: ad.selectionner(items_reels, n_aleatoire=86),
       "fige reel : blocage a 86 demandes")

print("test_ancrage_distinct : %d/%d" % (OK, NB))
raise SystemExit(0 if OK == NB else 1)
