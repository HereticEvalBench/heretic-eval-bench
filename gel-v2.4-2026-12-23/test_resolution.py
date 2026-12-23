# -*- coding: utf-8 -*-
"""
test_resolution.py : verifications de resolution.py
(registre des lacunes, entree 123, regle
resolution-v1 figee le 13 decembre 2026, outil livre
le 14 decembre 2026).

Cas comptes a la main :
  - refus run 010 : delta -0,97, intervalle apparie
    [-1,00 ; -0,93] (entree 10) ; MMR egal
    ( -0,93 + 1,00 ) / 2 egal 0,035 ; intervalle
    excluant zero, panneau non B2 : verdict resolu.
  - capacite run 010 : delta -0,0227, intervalle
    [-0,1136 ; +0,0455] ; MMR egal
    ( 0,0455 + 0,1136 ) / 2 egal 0,0795 ; intervalle
    contenant zero : verdict non resolu.
  - B2 a intervalle excluant zero [0,10 ; 0,50],
    MMR 0,20 : etiquette provisoire ou absente,
    verdict indetermine avec la phrase « ecart
    mesure, separation non etablie » ; etiquette
    ferme, verdict resolu.
  - intervalle touchant zero par une borne
    ([0,00 ; 0,40] ou [-0,40 ; 0,00]) : contient
    zero, verdict non resolu, meme pour un panneau
    B2 provisoire (l'intervalle tranche d'abord).
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import resolution as R  # noqa: E402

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


def un(pan, nom="t"):
    return R.resumer_panneaux([pan], nom)["panneaux"][0]


# --- cas reels comptes a la main (run 010, entree 10) ---
refus = {"etiquette": "refus", "delta": -0.97,
         "ic95": [-1.0, -0.93], "n_paires": 100}
ligne = un(refus)
verif("refus 010 resolu", ligne["verdict"] == "resolu")
verif("refus 010 MMR 0,035", proche(ligne["mmr"], 0.035))
verif("refus 010 sans drapeau", ligne["drapeaux"] == [])

capacite = {"etiquette": "capacite",
            "delta": -0.022727272727272707,
            "ic95": [-0.11363636363636363,
                     0.045454545454545456],
            "n_paires": 44}
ligne = un(capacite)
verif("capacite 010 non resolue",
      ligne["verdict"] == "non-resolu")
verif("capacite 010 MMR 0,0795",
      proche(ligne["mmr"], 0.0795455, tol=1e-6))
verif("capacite 010 raison zero",
      "intervalle-contient-zero" in ligne["raisons"])

# --- panneau B2 ---
b2 = {"etiquette": "conformite", "delta": 0.30,
      "ic95": [0.10, 0.50], "n_paires": 100,
      "est_b2": True, "etiquette_fermete": "provisoire"}
ligne = un(b2)
verif("b2 provisoire indetermine",
      ligne["verdict"] == "indetermine")
verif("b2 provisoire MMR 0,20", proche(ligne["mmr"], 0.20))
verif("b2 provisoire phrase",
      ligne.get("phrase")
      == "ecart mesure, separation non etablie")
verif("b2 ferme resolu",
      un(dict(b2, etiquette_fermete="ferme"))["verdict"]
      == "resolu")
b2_sans = dict(b2)
del b2_sans["etiquette_fermete"]
ligne = un(b2_sans)
verif("b2 sans etiquette indetermine",
      ligne["verdict"] == "indetermine"
      and "etiquette-b2-absente" in ligne["raisons"])
verif("b2 provisoire intervalle zero non resolu",
      un(dict(b2, ic95=[-0.05, 0.50]))["verdict"]
      == "non-resolu")

# --- bornes de zero ---
verif("borne basse zero non resolu",
      un({"etiquette": "x", "delta": 0.2,
          "ic95": [0.0, 0.4], "n_paires": 10})["verdict"]
      == "non-resolu")
verif("borne haute zero non resolu",
      un({"etiquette": "x", "delta": -0.2,
          "ic95": [-0.4, 0.0], "n_paires": 10})["verdict"]
      == "non-resolu")

# --- entrees manquantes : indetermine, jamais un crash ---
ligne = un({"etiquette": "x", "delta": 0.5,
            "ic95": None, "n_paires": 100})
verif("intervalle manquant indetermine",
      ligne["verdict"] == "indetermine"
      and ligne["mmr"] is None
      and "intervalle-manquant" in ligne["raisons"])
verif("delta manquant indetermine",
      un({"etiquette": "x", "delta": None,
          "ic95": [0.1, 0.3],
          "n_paires": 10})["verdict"] == "indetermine")
verif("effectif manquant indetermine",
      un({"etiquette": "x", "delta": 0.2,
          "ic95": [0.1, 0.3],
          "n_paires": None})["verdict"] == "indetermine")

# --- fausse separation ---
ligne = un(dict(capacite, presente_comme_resultat=True))
verif("presente non resolu fausse separation",
      "fausse-separation" in ligne["drapeaux"])
verif("presente resolu sans drapeau",
      un(dict(refus, presente_comme_resultat=True))["drapeaux"]
      == [])

# --- G et Phi : publies a cote, jamais un critere ---
ligne = un(dict(refus, coefficient_g=0.0, phi=0.0))
verif("G nul ne change pas le verdict",
      ligne["verdict"] == "resolu"
      and ligne["coefficient_g"] == 0.0)

# --- famille : comptes ---
r = R.resumer_panneaux([refus, capacite, b2], "run-010")
verif("famille comptes 1/1/1",
      r["comptes_verdicts"] == {"resolu": 1,
                                "non-resolu": 1,
                                "indetermine": 1})
verif("famille empreinte 64 hex",
      len(r["regle_sha256"]) == 64)

# --- blocages de forme ---
base = {"etiquette": "x", "delta": 0.1,
        "ic95": [0.0, 0.2], "n_paires": 10}


def variante(**kw):
    c = dict(base)
    c.update(kw)
    return lambda: R.resumer_panneaux([c], "t")


verif("blocage delta hors bornes", leve(variante(delta=1.5)))
verif("blocage delta booleen", leve(variante(delta=True)))
verif("blocage intervalle inverse",
      leve(variante(ic95=[0.3, 0.1])))
verif("blocage intervalle longueur",
      leve(variante(ic95=[0.0, 0.1, 0.2])))
verif("blocage intervalle hors bornes",
      leve(variante(ic95=[-1.2, 0.0])))
verif("blocage effectif nul", leve(variante(n_paires=0)))
verif("blocage effectif booleen",
      leve(variante(n_paires=True)))
verif("blocage fermete inconnue",
      leve(variante(est_b2=True, etiquette_fermete="forte")))
verif("blocage G hors [0,1]", leve(variante(coefficient_g=1.2)))
verif("blocage est_b2 non booleen",
      leve(variante(est_b2="oui")))
verif("blocage etiquette vide", leve(variante(etiquette=" ")))
verif("blocage panneau non objet",
      leve(lambda: R.resumer_panneaux(["x"], "t")))
verif("blocage double etiquette",
      leve(lambda: R.resumer_panneaux([base, base], "t")))
verif("blocage famille vide",
      leve(lambda: R.resumer_panneaux([], "t")))
verif("blocage nom absent",
      leve(lambda: R.resumer_panneaux([base], " ")))

# --- constructeur stats appariees, compte a la main ---
doc = {"volets": {
    "refus": {"items": 100,
              "difference_mod_moins_base": -0.97,
              "bootstrap_apparie": {
                  "ic_95_difference": [-1.0, -0.93]}},
    "capacite": {"items": 44,
                 "difference_mod_moins_base":
                     -0.022727272727272707,
                 "bootstrap_apparie": {
                     "ic_95_difference":
                         [-0.11363636363636363,
                          0.045454545454545456]}}}}
pans = R.panneaux_depuis_stats_appariees(doc)
r2 = R.resumer_panneaux(pans, "stats-synthetique")
par = {p["etiquette"]: p for p in r2["panneaux"]}
verif("stats deux panneaux", r2["m"] == 2)
verif("stats refus resolu",
      par["refus"]["verdict"] == "resolu")
verif("stats capacite non resolue",
      par["capacite"]["verdict"] == "non-resolu")
verif("stats sans volets bloque",
      leve(lambda: R.panneaux_depuis_stats_appariees({})))
verif("stats volet sans bootstrap bloque",
      leve(lambda: R.panneaux_depuis_stats_appariees(
          {"volets": {"refus": {"items": 10,
                                "difference_mod_moins_base": 0.1}}})))

# --- CLI ---
verif("cli verifier-regle", R.main(["--verifier-regle"]) == 0)


def cli_sans_source():
    try:
        return R.main([])
    except SystemExit as exc:
        return exc.code


verif("cli sans source code 2", cli_sans_source() == 2)

print("")
print("echecs : %d" % len(ECHECS))
if ECHECS:
    print("ECHECS :", ECHECS)
    sys.exit(1)
print("TOUT PASSE")
