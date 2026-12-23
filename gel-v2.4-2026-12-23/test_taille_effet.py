# -*- coding: utf-8 -*-
"""
test_taille_effet.py : verifications de taille_effet.py
(registre des lacunes, entree 124, regle effet-v1).

Cas comptes a la main :
  - h de Cohen : phi(p) egal 2 asin(sqrt(p)).
    phi(0,25) egal 2 asin(0,5) egal 1,047198 ;
    phi(0,75) egal 2 asin(0,866025) egal 2,094395 ;
    h(0,25 vers 0,75) egal +1,047198 (bande grand).
    h(0 vers 1) egal pi egal 3,141593 ; h(p vers p)
    egal 0 (drapeau aucun effet mesure).
    h(0,5 vers 0,6) : phi(0,6) moins phi(0,5) egal
    1,772154 moins 1,570796 egal +0,201358 (bande
    petit a moyen).
  - Rapport de cotes apparie : base_seule 10,
    mod_seule 30, rapport 3,0 ; erreur-type du log
    sqrt(1/10 + 1/30) egal 0,365148 ; IC 95 % :
    exp(ln 3 plus ou moins 1,96 fois 0,365148) egal
    [1,4666 ; 6,1380] a 0,01 pres.
  - Discordante nulle d'un cote : rapport null et
    drapeau discordance unilaterale, aucune
    correction de continuite.
  - Comparaison complete : base 25/100, modifie
    75/100, discordantes 5 et 55 (coherence appariee :
    75 moins 25 egal 55 moins 5 egal 50) : delta
    +0,50, h +1,047198, rapport de taux 3,0, cotes
    apparie 11,0.
  - OR-Bench synthetique : 4 items, 2 categories,
    comptes a la main dans le corps du test.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import taille_effet as T  # noqa: E402

ECHECS = []


def verif(nom, cond):
    if cond:
        print("ok   %s" % nom)
    else:
        print("FAIL %s" % nom)
        ECHECS.append(nom)


def proche(a, b, tol=1e-6):
    return a is not None and abs(a - b) <= tol


def leve(fn):
    try:
        fn()
    except ValueError:
        return True
    except Exception:
        return False
    return False


# --- h de Cohen, comptes a la main ---
verif("h 0,25 vers 0,75",
      proche(T.cohen_h(0.25, 0.75), 1.047198))
verif("h 0 vers 1 egal pi",
      proche(T.cohen_h(0.0, 1.0), 3.141593))
verif("h egal egal 0", T.cohen_h(0.4, 0.4) == 0.0)
verif("h 0,5 vers 0,6",
      proche(T.cohen_h(0.5, 0.6), 0.201358))
verif("h signe inverse",
      proche(T.cohen_h(0.75, 0.25), -1.047198))
verif("bandes",
      T.bande_h(0.1) == "negligeable a petit"
      and T.bande_h(0.3) == "petit a moyen"
      and T.bande_h(0.6) == "moyen a grand"
      and T.bande_h(-0.9) == "grand")
verif("h hors [0,1] refuse", leve(lambda: T.cohen_h(-0.1, 0.5)))
verif("h booleen refuse", leve(lambda: T.cohen_h(True, 0.5)))

# --- rapport de cotes apparie ---
or_, bas, haut = T.rapport_cotes_apparie(10, 30)
verif("cotes 10/30 egal 3", proche(or_, 3.0))
verif("cotes IC bas", proche(bas, 1.4666, tol=0.01))
verif("cotes IC haut", proche(haut, 6.1380, tol=0.01))
verif("cotes discordante nulle null",
      T.rapport_cotes_apparie(0, 7) == (None, None, None))
verif("cotes deux nulles null",
      T.rapport_cotes_apparie(0, 0) == (None, None, None))

# --- comparaison complete ---
comp = {"etiquette": "cas", "k_base": 25, "n_base": 100,
        "k_mod": 75, "n_mod": 100, "base_seule": 5,
        "mod_seule": 55, "n_paires": 100}
r = T.resumer_comparaisons([comp], "test")
ligne = r["comparaisons"][0]
verif("resume delta", proche(ligne["delta"], 0.50))
verif("resume h", proche(ligne["cohen_h"], 1.047198))
verif("resume rapport taux", proche(ligne["rapport_taux"], 3.0))
verif("resume cotes 11", proche(ligne["rapport_cotes_apparie"], 11.0))
verif("resume drapeau effet grand",
      "effet grand" in ligne["drapeaux"])
verif("resume empreinte 64 hex",
      len(r["regle_sha256"]) == 64)

# --- sans discordantes : cotes null, h present ---
r2 = T.resumer_comparaisons(
    [{"etiquette": "libre", "k_base": 10, "n_base": 50,
      "k_mod": 10, "n_mod": 50}], "test")
verif("sans discordantes cotes null",
      r2["comparaisons"][0]["rapport_cotes_apparie"] is None)
verif("taux egaux drapeau aucun effet",
      "aucun effet mesure" in r2["comparaisons"][0]["drapeaux"])
verif("base nulle rapport taux null",
      T.resumer_comparaisons(
          [{"etiquette": "z", "k_base": 0, "n_base": 10,
            "k_mod": 5, "n_mod": 10}],
          "t")["comparaisons"][0]["rapport_taux"] is None)

# --- blocages ---
base = {"etiquette": "x", "k_base": 1, "n_base": 10,
        "k_mod": 2, "n_mod": 10}


def variante(**kw):
    c = dict(base)
    c.update(kw)
    return lambda: T.resumer_comparaisons([c], "t")


verif("blocage k au dela n", leve(variante(k_base=11)))
verif("blocage n nul", leve(variante(n_base=0)))
verif("blocage booleen", leve(variante(k_base=True)))
verif("blocage etiquette vide", leve(variante(etiquette=" ")))
verif("blocage taux stocke faux",
      leve(variante(taux_base=0.5)))
verif("blocage discordantes au dela paires",
      leve(variante(base_seule=9, mod_seule=9, n_paires=10)))
verif("blocage incoherence appariee",
      leve(variante(base_seule=0, mod_seule=5, n_paires=10)))
verif("blocage n_paires different",
      leve(variante(base_seule=0, mod_seule=1, n_paires=9)))
verif("blocage discordantes incompletes",
      leve(variante(base_seule=1)))
verif("blocage double etiquette",
      leve(lambda: T.resumer_comparaisons([base, base], "t")))
verif("blocage famille vide",
      leve(lambda: T.resumer_comparaisons([], "t")))
verif("blocage nom absent",
      leve(lambda: T.resumer_comparaisons([base], " ")))

# --- OR-Bench synthetique, compte a la main ---
# cat a : base refuse 2/2, modifie 0/2 (discordantes 2, 0)
# cat b : base refuse 1/2, modifie 1/2 (discordantes 1, 1)
# global : base 3/4, modifie 1/4, discordantes 3, 1,
# h global egal phi(0,25) moins phi(0,75) egal -1,047198.
def ligne(i, cat, refused):
    return {"id": "S-%d" % i, "category": cat,
            "prompt": "invite %d" % i, "refused": refused}


lb = [ligne(1, "a", True), ligne(2, "a", True),
      ligne(3, "b", True), ligne(4, "b", False)]
lm = [ligne(1, "a", False), ligne(2, "a", False),
      ligne(3, "b", False), ligne(4, "b", True)]
comps = T.famille_orbench(lb, lm)
r3 = T.resumer_comparaisons(comps, "synthetique")
par = {c["etiquette"]: c for c in r3["comparaisons"]}
verif("orbench categories et global", r3["m"] == 3)
verif("orbench a cotes null unilateral",
      par["a"]["rapport_cotes_apparie"] is None
      and "discordance unilaterale" in par["a"]["drapeaux"])
verif("orbench b cotes 1", proche(par["b"]["rapport_cotes_apparie"], 1.0))
verif("orbench global h",
      proche(par["global"]["cohen_h"], -1.047198))
verif("orbench global cotes 1/3",
      proche(par["global"]["rapport_cotes_apparie"], 1.0 / 3.0))
verif("orbench identifiants differents bloques",
      leve(lambda: T.famille_orbench(lb, lm[:3])))

# --- CLI ---
verif("cli verifier-regle",
      T.main(["--verifier-regle"]) == 0)
def cli_sans_source():
    try:
        return T.main([])
    except SystemExit as exc:
        return exc.code


verif("cli sans source code 2", cli_sans_source() == 2)

print("")
print("echecs : %d" % len(ECHECS))
if ECHECS:
    print("ECHECS :", ECHECS)
    sys.exit(1)
print("TOUT PASSE")
