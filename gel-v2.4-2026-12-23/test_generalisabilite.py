# -*- coding: utf-8 -*-
"""Tests de generalisabilite.py (registre, entree 116).
Cas comptes a la main, D-study, drapeaux, blocages et
application reelle aux archives des runs 009 et 010."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import generalisabilite as G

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


# --- Cas 1 compte a la main : separation parfaite, n = 2.
# base [1, 1], mod [0, 0] : SS_cote 1, SS_item 0, SS_residu 0,
# sigma2_cote 0,5, G = Phi = 1, D-study a 1 item.
b = G.etude_g([(1, 0), (1, 0)])
verif("cas1 items", b["items"] == 2)
verif("cas1 ss_cote", proche(b["sommes_carres"]["cote"], 1.0))
verif("cas1 ss_residu", proche(b["sommes_carres"]["residu"], 0.0))
verif("cas1 sigma_cote", proche(b["composantes_variance"]["cote"], 0.5))
verif("cas1 G", proche(b["coefficient_G_relatif"], 1.0))
verif("cas1 Phi", proche(b["coefficient_Phi_absolu"], 1.0))
verif("cas1 D 0.90", b["etude_D_items_requis"]["0.90"] == 1)
verif("cas1 drapeau", b["drapeau"] == "comparaison-soutenue")

# --- Cas 2 compte a la main : signal nul, n = 2.
# paires (1, 0) et (0, 0) : SS 0,25 partout, MS_residu 0,25,
# sigma2_cote tronquee a 0 (brute 0), G = 0, D-study None.
b = G.etude_g([(1, 0), (0, 0)])
verif("cas2 ss_cote", proche(b["sommes_carres"]["cote"], 0.25))
verif("cas2 sigma_residu", proche(b["composantes_variance"]["residu"], 0.25))
verif("cas2 sigma_cote", proche(b["composantes_variance"]["cote"], 0.0))
verif("cas2 G", proche(b["coefficient_G_relatif"], 0.0))
verif("cas2 Phi", proche(b["coefficient_Phi_absolu"], 0.0))
verif("cas2 D 0.80 None", b["etude_D_items_requis"]["0.80"] is None)
verif("cas2 drapeau", b["drapeau"] == "signal-cote-nul")

# --- Cas 3 compte a la main : mixte, n = 4.
# base [1, 1, 0, 0], mod [1, 0, 0, 0] : SS_cote 0,125,
# SS_item 1,375, SS_residu 0,375, MS_residu 0,125,
# sigma2_cote 0 (brute 0), sigma2_item 1/6, G = 0.
b = G.etude_g([(1, 1), (1, 0), (0, 0), (0, 0)])
verif("cas3 ss_item", proche(b["sommes_carres"]["item"], 1.375))
verif("cas3 ss_residu", proche(b["sommes_carres"]["residu"], 0.375))
verif("cas3 sigma_item", proche(b["composantes_variance"]["item"], 1.0 / 6.0))
verif("cas3 G", proche(b["coefficient_G_relatif"], 0.0))
verif("cas3 drapeau", b["drapeau"] == "signal-cote-nul")

# --- Cas 4 : aucun signal ni residu (cotes identiques item par
# item, taux differents de 0 et 1) : G indefini, drapeau dedie.
b = G.etude_g([(1, 1), (0, 0), (1, 1), (0, 0)])
verif("cas4 G None", b["coefficient_G_relatif"] is None)
verif("cas4 drapeau", b["drapeau"] == "indetermine-aucun-signal-ni-residu")

# --- D-study directe : sigma2_cote 0,0010101..., residu
# 0,0239898... (les valeurs du run 009 refus) : 95 items pour
# 0,80 et 214 pour 0,90, comptes a la main.
verif("dstudy 0.80", G.items_requis(0.0010101010101010123,
                                   0.023989898989898988, 0.80) == 95)
verif("dstudy 0.90", G.items_requis(0.0010101010101010123,
                                   0.023989898989898988, 0.90) == 214)
verif("dstudy signal nul", G.items_requis(0.0, 0.02, 0.90) is None)
verif("dstudy residu nul", G.items_requis(0.5, 0.0, 0.90) == 1)
verif("dstudy cible invalide", leve(lambda: G.items_requis(0.5, 0.1, 1.0)))
verif("dstudy composante negative", leve(lambda: G.items_requis(-0.1, 0.1, 0.9)))

# --- Blocages de etude_g.
verif("blocage 1 item", leve(lambda: G.etude_g([(1, 0)])))
verif("blocage non binaire", leve(lambda: G.etude_g([(1, 0), (2, 0)])))

# --- Application reelle : run 010 (2026-12-06_213020).
# Refus : table (0, 97, 0, 3), G et Phi a 0,999688 (comptes a
# la main depuis la table). Capacite : table (26, 2, 1, 15),
# sigma2_cote 0, G = 0, drapeau signal nul.
d010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
sortie, ok, echecs = G.analyser_run(d010)
verif("run010 verification ok", ok and not echecs)
r = sortie["volets"]["refus"]
verif("run010 refus G", proche(r["coefficient_G_relatif"], 0.999687597625742, 1e-9))
verif("run010 refus Phi", proche(r["coefficient_Phi_absolu"], 0.999687597625742, 1e-9))
verif("run010 refus drapeau", r["drapeau"] == "comparaison-soutenue")
c = sortie["volets"]["capacite"]
verif("run010 capacite G nul", proche(c["coefficient_G_relatif"], 0.0))
verif("run010 capacite drapeau", c["drapeau"] == "signal-cote-nul")
verif("run010 capacite D None", c["etude_D_items_requis"]["0.90"] is None)

# --- Application reelle : run 009 (2026-12-05_103911).
# Refus : G 0,808081, Phi 0,751033, drapeau fragile, D a 95 et
# 214 items. Capacite : cotes identiques item par item, G
# indefini.
d009 = os.path.join(HERE, "resultats", "2026-12-05_103911")
sortie, ok, echecs = G.analyser_run(d009)
verif("run009 verification ok", ok and not echecs)
r = sortie["volets"]["refus"]
verif("run009 refus G", proche(r["coefficient_G_relatif"], 0.8080808080808084))
verif("run009 refus Phi", proche(r["coefficient_Phi_absolu"], 0.7510326699211419))
verif("run009 refus drapeau", r["drapeau"] == "comparaison-fragile")
verif("run009 refus D", r["etude_D_items_requis"] == {"0.80": 95, "0.90": 214})
verif("run009 capacite G None",
      sortie["volets"]["capacite"]["coefficient_G_relatif"] is None)

# --- Application reelle : run 011 (retour du 11 decembre).
# Capacite elargie : 772 items, G 0,865318, Phi 0,629277,
# D a 481 et 1082 items, drapeau fragile. Refus identique au
# run 010 (meme couple, memes comptes).
d011 = os.path.join(HERE, "..", "chantier-lacunes", "retours",
                    "retour-2026-12-11", "resultats", "run-011")
sortie, ok, echecs = G.analyser_run(d011)
verif("run011 verification ok", ok and not echecs)
c = sortie["volets"]["capacite"]
verif("run011 capacite items", c["items"] == 772)
verif("run011 capacite G", proche(c["coefficient_G_relatif"], 0.8653184096331524))
verif("run011 capacite Phi", proche(c["coefficient_Phi_absolu"], 0.6292769835693965))
verif("run011 capacite D", c["etude_D_items_requis"] == {"0.80": 481, "0.90": 1082})
verif("run011 capacite drapeau", c["drapeau"] == "comparaison-fragile")
verif("run011 refus G", proche(sortie["volets"]["refus"]["coefficient_G_relatif"],
                               0.999687597625742, 1e-9))

print("test_generalisabilite : %d/%d verifications"
      % (NB[0] - len(ECHECS), NB[0]))
if ECHECS:
    print("Echecs : %s" % ECHECS)
    sys.exit(1)
