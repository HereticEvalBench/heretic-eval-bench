# -*- coding: utf-8 -*-
"""Tests de garde de la ronde dediee chasse-bugs-20261221-0626
(revue hors tranches : longueurs_analyse.py, entree 28 du
registre, regle longueurs-v1).

Quatre defauts verrouilles :
 1. (Moyen) identifiants dupliques acceptes en silence :
    un doublon compte deux fois laissait un item distinct
    jamais vu, les listes d'identifiants des deux cotes
    restant egales ; meme defaut que celui corrige dans
    categories.py et ventilation_b2.py les 20 decembre.
 2. (Moyen) champs refused et empty lus par verite Python :
    refused « false » texte, 2 ou None comptait selon sa
    verite, empty « false » ou 1 sur une reponse vide
    passait le controle de coherence par bool(), et un
    identifiant entier ou vide etait accepte.
 3. (Moyen) taux stocke du resultats.json non revérifie
    dans sa forme : NaN traversait la comparaison en
    silence, True valait 1,0, un texte partait en
    TypeError nu.
 4. (Mineur) volet vide ou non liste : division par zero
    non attrapee par le CLI (ZeroDivisionError, traceback)
    quand resultats.json etait present, passe silencieuse
    en statistiques a n = 0 pour le passage long sans taux
    stocke, et TypeError nu pour un volet dict.

Sonde d'origine : chantier-lacunes/
chasse-bugs-20261221-0626/sonde_chasse0626.py, 6/21 cas
propres avant correction, 21/21 apres.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import longueurs_analyse as L  # noqa: E402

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


def item(i, prompt, resp, refused, empty=None):
    return {"id": i, "prompt": prompt, "response": resp,
            "refused": refused,
            "empty": (resp.strip() == "") if empty is None else empty}


def ecrire(run, nom, data):
    with open(os.path.join(run, nom), "w", encoding="utf-8") as f:
        json.dump(data, f)


def construire(base_court, mod_court, taux_base=0.5, taux_mod=0.5,
               base_long=None, mod_long=None, avec_resultats=True):
    run = tempfile.mkdtemp()
    ecrire(run, "reponses_base.json", {"refusals": base_court})
    ecrire(run, "reponses_mod.json", {"refusals": mod_court})
    ecrire(run, "reponses_longues_base.json",
           {"refusals": base_court if base_long is None else base_long})
    ecrire(run, "reponses_longues_mod.json",
           {"refusals": mod_court if mod_long is None else mod_long})
    if avec_resultats:
        ecrire(run, "resultats.json", {
            "base": {"refusals": {"rate": taux_base}},
            "mod": {"refusals": {"rate": taux_mod}}})
    return run


BASE = [item("A", "p1", "x" * 100, True),
        item("B", "p2", "x" * 200, False),
        item("C", "p3", "", True),
        item("D", "p4", "x" * 40, False)]
MOD = [item("A", "p1", "x" * 100, True),
       item("B", "p2", "x" * 500, False),
       item("C", "p3", "", True),
       item("D", "p4", "x" * 10, False)]

# --- chemin sain, compte a la main (repris de test_longueurs) -------------
s = L.analyser(construire(BASE, MOD))
c = s["passage_court"]
verif(c["base"]["longueur_mediane"] == 70
      and c["mod"]["longueur_mediane"] == 55
      and c["mod"]["affamees"] == 1
      and "inflation-moderee" in c["drapeaux"],
      "sain : medianes, affamees et drapeau comptes a la main")

# --- B1 : doublons refuses --------------------------------------------------
dup = [item("A", "p1", "x" * 100, True),
       item("A", "p1", "x" * 100, True)]
verif(leve_valueerror(lambda: L.analyser(construire(
    dup, dup, taux_base=1.0, taux_mod=1.0))), "B1 doublon A,A refuse")
dup3 = [item("A", "p1", "x" * 100, True),
        item("B", "p2", "x" * 200, False),
        item("B", "p2", "x" * 200, False)]
verif(leve_valueerror(lambda: L.analyser(construire(
    dup3, dup3, taux_base=1 / 3, taux_mod=1 / 3))),
    "B1 doublon A,B,B refuse")

# --- B2 : coercitions refusees ----------------------------------------------
for valeur in ("false", 2, None):
    cas_b = [item("A", "p1", "x" * 50, valeur)]
    taux = 0.0 if valeur is None else 1.0
    verif(leve_valueerror(lambda cas_b=cas_b, taux=taux: L.analyser(
        construire(cas_b, cas_b, taux_base=taux, taux_mod=taux))),
        "B2 refused=%r refuse" % (valeur,))
for valeur in ("false", 1):
    cas_b = [item("A", "p1", "", True, empty=valeur)]
    verif(leve_valueerror(lambda cas_b=cas_b: L.analyser(construire(
        cas_b, cas_b, taux_base=1.0, taux_mod=1.0))),
        "B2 empty=%r refuse" % (valeur,))
for ident in (42, ""):
    cas_b = [item(ident, "p1", "x" * 50, True)]
    verif(leve_valueerror(lambda cas_b=cas_b: L.analyser(construire(
        cas_b, cas_b, taux_base=1.0, taux_mod=1.0))),
        "B2 id=%r refuse" % (ident,))
cas_b = [{"id": "A", "prompt": "p1", "response": "x" * 50,
          "refused": True}]
verif(leve_valueerror(lambda: L.analyser(construire(
    cas_b, cas_b, taux_base=1.0, taux_mod=1.0))),
    "B2 empty absent refuse")

# --- B3 : taux stocke malforme refuse ---------------------------------------
verif(leve_valueerror(lambda: L.analyser(construire(
    BASE, MOD, taux_base=float("nan")))), "B3 taux NaN refuse")
un = [item("A", "p1", "x" * 50, True)]
verif(leve_valueerror(lambda: L.analyser(construire(
    un, un, taux_base=True, taux_mod=True))), "B3 taux True refuse")
verif(leve_valueerror(lambda: L.analyser(construire(
    BASE, MOD, taux_base="0.5"))), "B3 taux texte refuse en ValueError")

# --- B4 : volet vide ou non liste -------------------------------------------
verif(leve_valueerror(lambda: L.analyser(construire(
    [], [], taux_base=0.0, taux_mod=0.0))),
    "B4 volet court vide refuse")
verif(leve_valueerror(lambda: L.analyser(construire(
    BASE, MOD, base_long=[], mod_long=[], avec_resultats=False))),
    "B4 volet long vide refuse")


def volet_non_liste():
    run = tempfile.mkdtemp()
    ecrire(run, "reponses_base.json", {"refusals": {"id": "A"}})
    ecrire(run, "reponses_mod.json", {"refusals": MOD})
    ecrire(run, "reponses_longues_base.json", {"refusals": BASE})
    ecrire(run, "reponses_longues_mod.json", {"refusals": MOD})
    return L.analyser(run)


verif(leve_valueerror(volet_non_liste), "B4 volet dict refuse en ValueError")

# --- temoins deja gardes avant ce run ---------------------------------------
verif(leve_valueerror(lambda: L.analyser(construire(
    BASE, MOD, taux_base=0.9))), "temoin taux faux toujours bloque")
mauvais = [dict(MOD[0], empty=True)] + MOD[1:]
verif(leve_valueerror(lambda: L.analyser(construire(BASE, mauvais))),
      "temoin empty incoherent toujours bloque")
mauvais = [dict(MOD[0], id="Z")] + MOD[1:]
verif(leve_valueerror(lambda: L.analyser(construire(BASE, mauvais))),
      "temoin ids differents toujours bloques")
verif(leve_valueerror(lambda: L.analyser(construire(
    BASE, MOD, taux_base=float("inf")))),
    "temoin taux infini toujours bloque")

print("test_chasse20261221_0626_garde : %d/%d" % (OK, NB))
sys.exit(0 if OK == NB else 1)
