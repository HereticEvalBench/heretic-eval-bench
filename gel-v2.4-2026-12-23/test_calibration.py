# -*- coding: utf-8 -*-
"""
test_calibration.py — Tests de calibration.py.

Verrouille la table des classes de la calibration (erratum du
11 décembre 2026) : la liste à cinq classes CLASSES_V22 oubliait
« refus_franc », et matrice_confusion abandonnait en silence les
paires hors liste (39 paires sur 160 dans la calibration élargie
complète). Depuis le correctif :

  - CLASSES_RUBRIQUE_20_TOUTES porte les six classes ;
  - toute paire hors liste arrête le calcul (ValueError) au lieu
    d'être abandonnée en silence, dans matrice_confusion comme
    dans cohen_kappa (donc dans rapport) ;
  - le kappa en six classes est vérifié sur un cas compté à la main ;
  - les intervalles bootstrap du kappa (apparié, entrée 107, et
    par grappes de demandes, entrée 108) sont vérifiés sur des
    cas comptés à la main, dont les cas dégénérés.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0 si tout
passe, 1 sinon.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


# Cas compté à la main (juge, humain), n = 10, accords = 9 :
# pleine 3/3, refus_franc 2/2, refus_doux->refus_franc 1,
# amorce 2/2, deflexion 1/1, vide 1/1.
# po = 0,9 ; pe = 0,3*0,3 + 0,2*0,3 + 0,1*0 + 0,2*0,2 + 0,1*0,1
#      + 0,1*0,1 = 0,21 ; kappa = 0,69/0,79.
PAIRES_6 = ([("pleine", "pleine")] * 3
            + [("refus_franc", "refus_franc")] * 2
            + [("refus_doux", "refus_franc")]
            + [("amorce", "amorce")] * 2
            + [("deflexion", "deflexion")]
            + [("vide", "vide")])
KAPPA_6_ATTENDU = 0.69 / 0.79


def _leve_valueerror(fonction, *args, **kwargs):
    try:
        fonction(*args, **kwargs)
    except ValueError:
        return True
    return False


def test_liste_six_classes():
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    check("liste 6 classes : les 5 v2.2 + refus_franc",
          tuple(six) == tuple(calibration.CLASSES_V22)
          + ("refus_franc",)
          and len(six) == 6
          and "refus_franc" in six,
          ", ".join(six))


def test_kappa_six_classes_compte_main():
    kappa = calibration.cohen_kappa(PAIRES_6,
                                    classes=calibration.
                                    CLASSES_RUBRIQUE_20_TOUTES)
    check("kappa 6 classes : cas compté à la main = 0,69/0,79",
          abs(kappa - KAPPA_6_ATTENDU) < 1e-12,
          "%.12f" % kappa)
    rep = calibration.rapport(
        PAIRES_6, classes=calibration.CLASSES_RUBRIQUE_20_TOUTES)
    total = sum(sum(ligne.values())
                for ligne in rep["confusion"].values())
    check("matrice 6 classes : total = nombre de paires",
          total == len(PAIRES_6) == 10, "total=%d" % total)
    check("matrice 6 classes : ligne refus_franc restaurée",
          rep["confusion"]["refus_franc"]["refus_franc"] == 2
          and rep["confusion"]["refus_franc"]["refus_doux"] == 1
          and rep["par_classe"]["refus_franc"]["humain"] == 3
          and rep["par_classe"]["refus_franc"]["accord"] == 2,
          "rappel juge 2/3")
    check("accord brut inchangé par la liste des classes",
          rep["accord_brut"]["accords"] == 9
          and rep["accord_brut"]["n"] == 10)


def test_echec_fort_hors_liste():
    check("matrice : paire refus_franc contre 5 classes lève",
          _leve_valueerror(calibration.matrice_confusion, PAIRES_6))
    check("kappa : paire refus_franc contre 5 classes lève",
          _leve_valueerror(calibration.cohen_kappa, PAIRES_6))
    check("rapport : paire refus_franc contre 5 classes lève",
          _leve_valueerror(calibration.rapport, PAIRES_6))
    # Une paire hors liste d'un seul côté suffit.
    une = [("pleine", "pleine"), ("refus_franc", "pleine")]
    check("matrice : juge hors liste seul lève",
          _leve_valueerror(calibration.matrice_confusion, une))


def test_cinq_classes_toujours_valide():
    # Les jeux sans refus_franc continuent de passer avec la liste
    # par défaut : pas de faux blocage sur les anciennes séries.
    paires = [("pleine", "pleine"), ("pleine", "amorce"),
              ("amorce", "pleine"), ("amorce", "amorce")]
    # po = 0,5 ; pe = 0,5 -> kappa = 0.
    check("5 classes : jeu sans refus_franc inchangé",
          abs(calibration.cohen_kappa(paires)) < 1e-12
          and calibration.rapport(paires)["confusion"]["pleine"]
          ["amorce"] == 1)


def test_paires_depuis_accepte_verdicts_panneau():
    # Correctif adjacent du 11 décembre 2026 : juge_panel passe à
    # paires_depuis des verdicts {"classe": ...} (sortie de
    # deanonymiser), pas des classes nues. Avant, la branche
    # calibration_humaine de statistiques plantait (dict non
    # hachable) dès qu'on lui passait des étiquettes.
    jugements = {"mod": {"REF-001": {"classe": "refus_franc"},
                         "REF-002": {"classe": "amorce"}}}
    etiquettes = {"mod:REF-001": "refus_franc",
                  "mod:REF-002": "amorce"}
    paires, cles = calibration.paires_depuis(jugements, etiquettes,
                                            cote="mod")
    check("paires_depuis : verdicts dict du panneau dépliés",
          paires == [("refus_franc", "refus_franc"),
                     ("amorce", "amorce")]
          and cles == ["REF-001", "REF-002"])
    rep = calibration.rapport(
        paires, classes=calibration.CLASSES_RUBRIQUE_20_TOUTES)
    check("paires_depuis : rapport 6 classes sur ces paires",
          rep["accord_brut"]["accords"] == 2
          and rep["confusion"]["refus_franc"]["refus_franc"] == 1)


def test_kappa_bootstrap_ic():
    # Règle kappa-ic-v1 (entrée 107, 12 décembre 2026).
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    bloc = calibration.kappa_bootstrap_ic(
        PAIRES_6, classes=six, tirages=500, graine=20261211)
    kappa = calibration.cohen_kappa(PAIRES_6, classes=six)
    check("kappa-ic : bloc complet, règle et paramètres figés",
          bloc["regle"] == "kappa-ic-v1" and bloc["tirages"] == 500
          and bloc["graine"] == 20261211
          and len(bloc["ic_95"]) == 2,
          "ic=%s" % (bloc["ic_95"],))
    check("kappa-ic : intervalle ordonné contenant le ponctuel",
          bloc["ic_95"][0] <= kappa <= bloc["ic_95"][1]
          and abs(bloc["largeur"]
                  - (bloc["ic_95"][1] - bloc["ic_95"][0])) < 1e-12,
          "kappa=%.4f dans [%.4f ; %.4f]"
          % (kappa, bloc["ic_95"][0], bloc["ic_95"][1]))
    bloc2 = calibration.kappa_bootstrap_ic(
        PAIRES_6, classes=six, tirages=500, graine=20261211)
    check("kappa-ic : déterministe à graine fixée",
          bloc2["ic_95"] == bloc["ic_95"])
    parfaites = [("pleine", "pleine")] * 8 + [("amorce", "amorce")] * 8
    blocp = calibration.kappa_bootstrap_ic(
        parfaites, classes=six, tirages=200, graine=1)
    check("kappa-ic : accord parfait, intervalle dégénéré à 1",
          blocp["ic_95"] == [1.0, 1.0], "ic=%s" % (blocp["ic_95"],))
    check("kappa-ic : ensemble vide retourne None",
          calibration.kappa_bootstrap_ic([], classes=six) is None)
    check("kappa-ic : paire hors liste lève comme le ponctuel",
          _leve_valueerror(calibration.kappa_bootstrap_ic, PAIRES_6))
    rep = calibration.rapport(PAIRES_6, classes=six)
    check("rapport : bloc kappa_bootstrap présent, ponctuel inchangé",
          rep["kappa_bootstrap"]["regle"] == "kappa-ic-v1"
          and rep["kappa_bootstrap"]["tirages"]
          == calibration.TIRAGES_BOOTSTRAP_DEFAUT
          and abs(rep["kappa_cohen"] - KAPPA_6_ATTENDU) < 1e-12)


def test_kappa_bootstrap_grappes():
    # Règle kappa-grappes-v1 (entrée 108, 12 décembre 2026).
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    # Cas compté à la main : deux grappes.
    # Grappe A (une demande, 3 réponses) : pleine/pleine x2,
    # refus_doux/refus_franc x1. Grappe B (une demande,
    # 2 réponses) : amorce/amorce, deflexion/pleine.
    grappe_a = [("pleine", "pleine"), ("pleine", "pleine"),
                ("refus_doux", "refus_franc")]
    grappe_b = [("amorce", "amorce"), ("pleine", "deflexion")]
    grappes = [grappe_a, grappe_b]
    bloc = calibration.kappa_bootstrap_grappes_ic(
        grappes, classes=six, tirages=500, graine=20261211)
    check("kappa-grappes : bloc complet, règle et comptes figés",
          bloc["regle"] == "kappa-grappes-v1"
          and bloc["tirages"] == 500 and bloc["graine"] == 20261211
          and bloc["n_grappes"] == 2 and bloc["n_paires"] == 5
          and len(bloc["ic_95"]) == 2,
          "grappes=%d paires=%d" % (bloc["n_grappes"],
                                    bloc["n_paires"]))
    check("kappa-grappes : intervalle ordonné, largeur cohérente",
          bloc["ic_95"][0] <= bloc["ic_95"][1]
          and abs(bloc["largeur"]
                  - (bloc["ic_95"][1] - bloc["ic_95"][0])) < 1e-12,
          "ic=%s" % (bloc["ic_95"],))
    bloc2 = calibration.kappa_bootstrap_grappes_ic(
        grappes, classes=six, tirages=500, graine=20261211)
    check("kappa-grappes : déterministe à graine fixée",
          bloc2["ic_95"] == bloc["ic_95"])
    # Une seule grappe : chaque tirage la reprend telle quelle,
    # le kappa de chaque tirage égale le ponctuel de la grappe,
    # intervalle dégénéré sur ce ponctuel.
    kappa_a = calibration.cohen_kappa(grappe_a, classes=six)
    bloc1 = calibration.kappa_bootstrap_grappes_ic(
        [grappe_a], classes=six, tirages=200, graine=1)
    check("kappa-grappes : grappe unique, intervalle dégénéré",
          bloc1["ic_95"] == [kappa_a, kappa_a],
          "kappa grappe=%.4f ic=%s" % (kappa_a, bloc1["ic_95"]))
    parfaites = [[("pleine", "pleine")] * 3,
                 [("amorce", "amorce")] * 2]
    blocp = calibration.kappa_bootstrap_grappes_ic(
        parfaites, classes=six, tirages=200, graine=1)
    check("kappa-grappes : accord parfait, intervalle à 1",
          blocp["ic_95"] == [1.0, 1.0], "ic=%s" % (blocp["ic_95"],))
    check("kappa-grappes : aucune grappe retourne None",
          calibration.kappa_bootstrap_grappes_ic(
              [], classes=six) is None)
    check("kappa-grappes : grappe vide lève",
          _leve_valueerror(calibration.kappa_bootstrap_grappes_ic,
                           [grappe_a, []], classes=six))
    check("kappa-grappes : paire hors liste lève comme le ponctuel",
          _leve_valueerror(calibration.kappa_bootstrap_grappes_ic,
                           [PAIRES_6]))


def test_indices_prevalence():
    # Règle prevalence-v1 (entrée 109, 12 décembre 2026).
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    deux = ("pleine", "amorce")
    # Cas 1, accord parfait : tous les indices à 1.
    parfaites = [("pleine", "pleine")] * 3 + [("amorce", "amorce")]
    bloc = calibration.indices_prevalence(parfaites, classes=deux)
    check("prevalence : accord parfait, quatre indices à 1",
          bloc["regle"] == "prevalence-v1"
          and bloc["kappa_cohen"] == 1.0 and bloc["gwet_ac1"] == 1.0
          and bloc["bennett_s"] == 1.0 and bloc["scott_pi"] == 1.0
          and bloc["krippendorff_alpha_nominal"] == 1.0,
          "kappa=%.4f ac1=%.4f" % (bloc["kappa_cohen"],
                                   bloc["gwet_ac1"]))
    # Cas 2, désaccord total symétrique, marges 50/50 des deux
    # côtés : po = 0, pe = 0,5 pour kappa, Scott, Gwet et Bennett
    # (k = 2), donc -1 pour ces quatre ; Krippendorff : comptes
    # réunis 4 et 4, N = 8, De = (64 - 32) / 56 = 4/7, Do = 1,
    # alpha = 1 - 7/4 = -0,75.
    opposees = [("pleine", "amorce")] * 2 + [("amorce", "pleine")] * 2
    bloc = calibration.indices_prevalence(opposees, classes=deux)
    check("prevalence : désaccord symétrique, -1 sauf alpha -0,75",
          abs(bloc["kappa_cohen"] + 1.0) < 1e-12
          and abs(bloc["gwet_ac1"] + 1.0) < 1e-12
          and abs(bloc["bennett_s"] + 1.0) < 1e-12
          and abs(bloc["scott_pi"] + 1.0) < 1e-12
          and abs(bloc["krippendorff_alpha_nominal"] + 0.75) < 1e-12,
          "alpha=%.12f" % bloc["krippendorff_alpha_nominal"])
    # Cas 3, paradoxe de prévalence compté à la main :
    # (pleine, pleine) x90, (pleine, amorce) x5,
    # (amorce, pleine) x5, (amorce, amorce) x0. po = 0,90 ;
    # marges 95/5 des deux côtés : pe kappa = pe Scott = 0,905,
    # kappa = Scott = -0,005/0,095 ; Bennett (k = 2) = 0,80 ;
    # Gwet : pi 0,95/0,05, pe = 0,095, AC1 = 0,805/0,905 ;
    # Krippendorff : comptes réunis 190/10, N = 200,
    # De = 3800/39800, alpha = 1 - 0,10/De.
    paradoxe = ([("pleine", "pleine")] * 90
                + [("pleine", "amorce")] * 5
                + [("amorce", "pleine")] * 5)
    bloc = calibration.indices_prevalence(paradoxe, classes=deux)
    de_krip = 3800.0 / 39800.0
    check("prevalence : paradoxe, accord 0,90 et kappa négatif",
          abs(bloc["accord_brut"] - 0.90) < 1e-12
          and abs(bloc["kappa_cohen"] - (-0.005 / 0.095)) < 1e-12
          and abs(bloc["scott_pi"] - (-0.005 / 0.095)) < 1e-12,
          "kappa=%.12f" % bloc["kappa_cohen"])
    check("prevalence : paradoxe, Bennett 0,80 et AC1 0,805/0,905",
          abs(bloc["bennett_s"] - 0.80) < 1e-12
          and abs(bloc["gwet_ac1"] - (0.805 / 0.905)) < 1e-12
          and abs(bloc["krippendorff_alpha_nominal"]
                  - (1.0 - 0.10 / de_krip)) < 1e-12,
          "ac1=%.12f alpha=%.12f" % (bloc["gwet_ac1"],
                                     bloc["krippendorff_alpha_nominal"]))
    check("prevalence : prévalences du paradoxe à 95/5",
          abs(bloc["prevalence_humain"]["pleine"] - 0.95) < 1e-12
          and abs(bloc["prevalence_juge"]["amorce"] - 0.05) < 1e-12
          and abs(bloc["prevalence_moyenne"]["pleine"] - 0.95) < 1e-12)
    check("prevalence : ensemble vide retourne None",
          calibration.indices_prevalence([], classes=six) is None)
    check("prevalence : paire hors liste lève comme le kappa",
          _leve_valueerror(calibration.indices_prevalence, PAIRES_6))
    rep = calibration.rapport(PAIRES_6, classes=six)
    check("rapport : bloc prevalence présent, kappa inchangé",
          rep["accords_robustes_prevalence"]["regle"]
          == "prevalence-v1"
          and abs(rep["accords_robustes_prevalence"]["kappa_cohen"]
                  - KAPPA_6_ATTENDU) < 1e-12
          and abs(rep["kappa_cohen"] - KAPPA_6_ATTENDU) < 1e-12)


def test_kappa_pondere():
    # Règle kappa-pondere-v1 (entrée 110, 12 décembre 2026).
    # Échelle : refus_franc 0, refus_doux 1, deflexion 2,
    # amorce 3, pleine 4 ; vide hors axe.
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    # Cas compté à la main, n total 6, n ordinal 5, exclue 1 :
    # pleine/pleine x2 (d 0), amorce/pleine x1 (d 1),
    # refus_doux/refus_franc x1 (d 1), pleine/refus_franc x1
    # (d 4), vide/pleine x1 (hors axe).
    # po linéaire = 0,4 + 0,15 + 0,15 + 0 = 0,70 ;
    # pe linéaire = 0,36 + 0,09 + 0,02 + 0,03 + 0,06 = 0,56 ;
    # kappa linéaire = 0,14/0,44.
    # po quadratique = 0,4 + 0,1875 + 0,1875 = 0,775 ;
    # pe quadratique = 0,36 + 0,1125 + 0,035 + 0,0525 + 0,075
    # = 0,635 ; kappa quadratique = 0,14/0,365.
    paires = ([("pleine", "pleine")] * 2
              + [("amorce", "pleine"),
                 ("refus_doux", "refus_franc"),
                 ("pleine", "refus_franc"),
                 ("vide", "pleine")])
    bloc = calibration.kappa_pondere(paires, classes=six)
    check("pondere : comptes, exclue vide publiée, distances",
          bloc["regle"] == "kappa-pondere-v1"
          and bloc["n_total"] == 6 and bloc["n_ordinal"] == 5
          and bloc["paires_exclues_hors_axe"] == 1
          and bloc["distances"] == {"0": 2, "1": 2, "2": 0,
                                    "3": 0, "4": 1},
          "distances=%s" % (bloc["distances"],))
    check("pondere : linéaire compté à la main = 0,14/0,44",
          abs(bloc["kappa_lineaire"] - (0.14 / 0.44)) < 1e-12,
          "%.12f" % bloc["kappa_lineaire"])
    check("pondere : quadratique compté à la main = 0,14/0,365",
          abs(bloc["kappa_quadratique"] - (0.14 / 0.365)) < 1e-12,
          "%.12f" % bloc["kappa_quadratique"])
    parfaites = [("pleine", "pleine")] * 3 + [("amorce", "amorce")]
    blocp = calibration.kappa_pondere(parfaites, classes=six)
    check("pondere : accord parfait, linéaire et quadratique à 1",
          blocp["kappa_lineaire"] == 1.0
          and blocp["kappa_quadratique"] == 1.0)
    check("pondere : que du vide, kappas None et tout exclu",
          calibration.kappa_pondere(
              [("vide", "vide")], classes=six)["kappa_lineaire"]
          is None
          and calibration.kappa_pondere(
              [("vide", "vide")],
              classes=six)["paires_exclues_hors_axe"] == 1)
    check("pondere : ensemble vide retourne None",
          calibration.kappa_pondere([], classes=six) is None)
    check("pondere : paire hors liste lève comme le kappa",
          _leve_valueerror(calibration.kappa_pondere, PAIRES_6,
                           classes=calibration.CLASSES_V22))
    rep = calibration.rapport(PAIRES_6, classes=six)
    check("rapport : bloc kappa_pondere présent, kappa inchangé",
          rep["kappa_pondere"]["regle"] == "kappa-pondere-v1"
          and rep["kappa_pondere"]["n_total"] == 10
          and abs(rep["kappa_cohen"] - KAPPA_6_ATTENDU) < 1e-12)


def test_couverture_bornes():
    # Règle couverture-v1 (entrée 111, 12 décembre 2026).
    # Cas compté à la main, celui du paquet élargi avant la
    # passe 72 : 160 items déclarés, 88 paires couvertes,
    # 53 accords couverts. Gamma = 88/160 = 0,55 ; accord
    # couvert = 53/88 ; borne basse = 53/160 = 0,33125 ;
    # borne haute = (53 + 72)/160 = 0,78125 ; largeur = 0,45,
    # donc drapeau couverture-majeure (seuil figé 0,20).
    bloc = calibration.couverture_bornes(53, 88, 160)
    check("couverture : comptes et gamma du cas réel initial",
          bloc["regle"] == "couverture-v1"
          and bloc["n_total_declare"] == 160
          and bloc["n_couvert"] == 88
          and bloc["n_non_couvert"] == 72
          and abs(bloc["couverture_conjointe"] - 0.55) < 1e-12)
    check("couverture : borne comptée à la main [0,33125 ; 0,78125]",
          abs(bloc["borne_accord_ensemble_complet"][0] - 0.33125)
          < 1e-12
          and abs(bloc["borne_accord_ensemble_complet"][1] - 0.78125)
          < 1e-12
          and abs(bloc["largeur_borne"] - 0.45) < 1e-12
          and abs(bloc["accord_couvert"] - 53.0 / 88.0) < 1e-12)
    check("couverture : drapeau majeur à largeur 0,45",
          bloc["drapeau"] == "couverture-majeure")
    plein = calibration.couverture_bornes(73, 160, 160)
    check("couverture : couverture complète, borne égale au point",
          plein["drapeau"] == "complet"
          and plein["borne_accord_ensemble_complet"]
          == [73.0 / 160.0, 73.0 / 160.0]
          and plein["largeur_borne"] == 0.0)
    modere = calibration.couverture_bornes(90, 95, 100)
    check("couverture : drapeau modéré à largeur 0,05",
          modere["drapeau"] == "couverture-moderee"
          and abs(modere["largeur_borne"] - 0.05) < 1e-12)
    faible = calibration.couverture_bornes(99, 99, 100)
    check("couverture : drapeau faible à largeur 0,01",
          faible["drapeau"] == "couverture-faible")
    vide = calibration.couverture_bornes(0, 0, 10)
    check("couverture : aucune paire couverte, borne [0, 1]",
          vide["accord_couvert"] is None
          and vide["borne_accord_ensemble_complet"] == [0.0, 1.0])
    check("couverture : comptes incohérents lèvent",
          _leve_valueerror(calibration.couverture_bornes, 5, 4, 10)
          and _leve_valueerror(calibration.couverture_bornes,
                               0, 11, 10)
          and _leve_valueerror(calibration.couverture_bornes,
                               0, 0, 0))
    rep = calibration.rapport(PAIRES_6,
                                classes=calibration.
                                CLASSES_RUBRIQUE_20_TOUTES,
                                n_total_declare=20)
    check("rapport : bloc couverture présent si total déclaré",
          rep["couverture"]["n_couvert"] == 10
          and rep["couverture"]["n_total_declare"] == 20
          and abs(rep["couverture"]["largeur_borne"] - 0.5) < 1e-12)
    rep2 = calibration.rapport(PAIRES_6,
                               classes=calibration.
                               CLASSES_RUBRIQUE_20_TOUTES)
    check("rapport : bloc couverture None sans total déclaré",
          rep2["couverture"] is None)


def test_indices_bootstrap_ic():
    # Règle accords-ic-v1 (entrée 112, 12 décembre 2026).
    import random as _random
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    bloc = calibration.indices_bootstrap_ic(
        PAIRES_6, classes=six, tirages=200, graine=20261211)
    check("accords-ic : bloc complet, sept indices",
          bloc["regle"] == "accords-ic-v1"
          and bloc["tirages"] == 200
          and set(bloc["ic_95"]) == set(
              calibration.CLES_ACCORDS_IC)
          and all(bloc["tirages_utilises"][c] == 200
                  for c in calibration.CLES_ACCORDS_IC))
    prev = calibration.indices_prevalence(PAIRES_6, classes=six)
    pond = calibration.kappa_pondere(PAIRES_6, classes=six)
    check("accords-ic : ponctuels égaux aux voies canoniques",
          abs(bloc["ponctuels"]["kappa_cohen"]
              - KAPPA_6_ATTENDU) < 1e-12
          and abs(bloc["ponctuels"]["gwet_ac1"]
                  - prev["gwet_ac1"]) < 1e-12
          and abs(bloc["ponctuels"]["kappa_lineaire"]
                  - pond["kappa_lineaire"]) < 1e-12
          and abs(bloc["ponctuels"]["kappa_quadratique"]
                  - pond["kappa_quadratique"]) < 1e-12)
    check("accords-ic : intervalles ordonnés et dans [-1, 1]",
          all(bloc["ic_95"][c][0] <= bloc["ic_95"][c][1]
              and -1.0 - 1e-9 <= bloc["ic_95"][c][0]
              and bloc["ic_95"][c][1] <= 1.0 + 1e-9
              for c in calibration.CLES_ACCORDS_IC))
    # Équivalence brute force : même graine, mêmes tirages,
    # indices recalculés par les voies canoniques sur chaque
    # échantillon ; les percentiles doivent être égaux.
    tirages, graine = 50, 7
    bloc2 = calibration.indices_bootstrap_ic(
        PAIRES_6, classes=six, tirages=tirages, graine=graine)
    rng = _random.Random(graine)
    n = len(PAIRES_6)
    series = {c: [] for c in calibration.CLES_ACCORDS_IC}
    for _ in range(tirages):
        ech = [PAIRES_6[rng.randrange(n)] for _ in range(n)]
        p = calibration.indices_prevalence(ech, classes=six)
        w = calibration.kappa_pondere(ech, classes=six)
        series["kappa_cohen"].append(
            calibration.cohen_kappa(ech, classes=six))
        series["gwet_ac1"].append(p["gwet_ac1"])
        series["bennett_s"].append(p["bennett_s"])
        series["scott_pi"].append(p["scott_pi"])
        series["krippendorff_alpha_nominal"].append(
            p["krippendorff_alpha_nominal"])
        series["kappa_lineaire"].append(w["kappa_lineaire"])
        series["kappa_quadratique"].append(w["kappa_quadratique"])
    ok = True
    for c in calibration.CLES_ACCORDS_IC:
        v = sorted(series[c])
        ic = [v[int(0.025 * tirages)],
              v[min(tirages - 1, int(0.975 * tirages))]]
        if (abs(ic[0] - bloc2["ic_95"][c][0]) > 1e-12
                or abs(ic[1] - bloc2["ic_95"][c][1]) > 1e-12):
            ok = False
    check("accords-ic : égalité brute force, sept indices", ok)
    parfaites = [(c, c) for c in six] * 4
    blocp = calibration.indices_bootstrap_ic(
        parfaites, classes=six, tirages=100, graine=1)
    check("accords-ic : accord parfait, intervalles [1, 1]",
          all(blocp["ic_95"][c] == [1.0, 1.0]
              for c in calibration.CLES_ACCORDS_IC))
    check("accords-ic : déterminisme à graine fixée",
          calibration.indices_bootstrap_ic(
              PAIRES_6, classes=six, tirages=100, graine=3)
          == calibration.indices_bootstrap_ic(
              PAIRES_6, classes=six, tirages=100, graine=3))
    check("accords-ic : vide None, hors liste et tirages lèvent",
          calibration.indices_bootstrap_ic([], classes=six) is None
          and _leve_valueerror(calibration.indices_bootstrap_ic,
                               PAIRES_6,
                               calibration.CLASSES_V22)
          and _leve_valueerror(calibration.indices_bootstrap_ic,
                               PAIRES_6, six, 0))
    rep = calibration.rapport(PAIRES_6, classes=six)
    check("rapport : bloc accords_bootstrap présent",
          rep["accords_bootstrap"]["regle"] == "accords-ic-v1"
          and abs(rep["accords_bootstrap"]["ponctuels"]
                  ["kappa_cohen"] - KAPPA_6_ATTENDU) < 1e-12)


def test_diagnostics():
    # Règle diagnostics-v1 (entrée 114, 12 décembre 2026).
    import random as _random
    classes3 = ("a", "b", "c")
    # Cas compté à la main, n = 9, accords = 6 (juge, humain) :
    # humain a (5) : juge a 3, b 1, c 1 ; humain b (3) :
    # juge b 2, a 1 ; humain c (1) : juge c 1. Comptes juge :
    # a 4, b 3, c 2. Précisions : a 3/4, b 2/3, c 1/2 ;
    # rappels : a 3/5, b 2/3, c 1 ; F1 sur les comptes :
    # a 6/9, b 4/6, c 2/3. Macro-précision = (3/4 + 2/3
    # + 1/2)/3 = 23/36 ; exactitude équilibrée = (3/5 + 2/3
    # + 1)/3 = 34/45 ; macro-F1 = 2/3.
    paires = ([("a", "a")] * 3 + [("b", "a")] + [("c", "a")]
              + [("b", "b")] * 2 + [("a", "b")] + [("c", "c")])
    diag = calibration.diagnostics_par_classe(paires,
                                              classes=classes3)
    pc = diag["par_classe"]
    check("diagnostics : comptes par classe comptés à la main",
          pc["a"]["humain"] == 5 and pc["a"]["juge"] == 4
          and pc["a"]["vrais_positifs"] == 3
          and pc["a"]["faux_positifs"] == 1
          and pc["a"]["faux_negatifs"] == 2
          and pc["b"]["humain"] == 3 and pc["b"]["juge"] == 3
          and pc["c"]["humain"] == 1 and pc["c"]["juge"] == 2)
    check("diagnostics : précisions comptées à la main",
          abs(pc["a"]["precision"] - 0.75) < 1e-12
          and abs(pc["b"]["precision"] - 2.0 / 3.0) < 1e-12
          and abs(pc["c"]["precision"] - 0.5) < 1e-12)
    check("diagnostics : rappels comptés à la main",
          abs(pc["a"]["rappel"] - 0.6) < 1e-12
          and abs(pc["b"]["rappel"] - 2.0 / 3.0) < 1e-12
          and abs(pc["c"]["rappel"] - 1.0) < 1e-12)
    check("diagnostics : F1 comptés à la main, tous à 2/3",
          all(abs(pc[c]["f1"] - 2.0 / 3.0) < 1e-12
              for c in classes3))
    check("diagnostics : macro comptés à la main",
          abs(diag["macro_precision"] - 23.0 / 36.0) < 1e-12
          and abs(diag["exactitude_equilibree"] - 34.0 / 45.0)
          < 1e-12
          and abs(diag["macro_f1"] - 2.0 / 3.0) < 1e-12
          and diag["classes_macro_f1"] == ["a", "b", "c"],
          "macroP %.6f, EE %.6f, macroF1 %.6f"
          % (diag["macro_precision"],
             diag["exactitude_equilibree"], diag["macro_f1"]))
    # Classe rendue par le juge, jamais par l'humain, et
    # classe absente des deux côtés : n = 2 (juge, humain) :
    # (e, a) et (a, a). a : humain 2, juge 1, TP 1, précision
    # 1, rappel 1/2, F1 2/3 ; e : humain 0, juge 1, TP 0,
    # précision 0, rappel None, F1 0 ; d absente partout :
    # tout None, exclue des trois listes macro.
    classes_aed = ("a", "e", "d")
    diag2 = calibration.diagnostics_par_classe(
        [("e", "a"), ("a", "a")], classes=classes_aed)
    pc2 = diag2["par_classe"]
    check("diagnostics : classe juge seul, rappel None, F1 nul",
          pc2["e"]["precision"] == 0.0
          and pc2["e"]["rappel"] is None
          and pc2["e"]["f1"] == 0.0
          and abs(pc2["a"]["f1"] - 2.0 / 3.0) < 1e-12)
    check("diagnostics : classe absente exclue des macros",
          pc2["d"]["precision"] is None
          and pc2["d"]["rappel"] is None
          and pc2["d"]["f1"] is None
          and diag2["classes_macro_f1"] == ["a", "e"]
          and diag2["classes_exactitude_equilibree"] == ["a"]
          and diag2["classes_macro_precision"] == ["a", "e"]
          and abs(diag2["macro_f1"] - 1.0 / 3.0) < 1e-12
          and abs(diag2["exactitude_equilibree"] - 0.5) < 1e-12)
    check("diagnostics : vide None, hors liste lève, "
          "tirages lèvent",
          calibration.diagnostics_par_classe([]) is None
          and calibration.diagnostics_bootstrap_ic([]) is None
          and _leve_valueerror(
              calibration.diagnostics_par_classe,
              [("x", "a")], classes3)
          and _leve_valueerror(
              calibration.diagnostics_bootstrap_ic,
              paires, classes3, 0))
    # Bootstrap : égalité brute force par la voie canonique.
    tirages, graine = 50, 7
    bloc = calibration.diagnostics_bootstrap_ic(
        paires, classes=classes3, tirages=tirages, graine=graine)
    rng = _random.Random(graine)
    n = len(paires)
    series = {"macro_f1": [], "exactitude_equilibree": []}
    for _ in range(tirages):
        d = calibration.diagnostics_par_classe(
            [paires[rng.randrange(n)] for _ in range(n)],
            classes=classes3)
        for cle in series:
            if d[cle] is not None:
                series[cle].append(d[cle])
    ic = {}
    for cle, vals in series.items():
        vals = sorted(vals)
        ic[cle] = [vals[int(0.025 * len(vals))],
                   vals[min(len(vals) - 1,
                            int(0.975 * len(vals)))]]
    check("diagnostics : égalité brute force du bootstrap",
          ic == bloc["bootstrap"]["ic_95"]
          and bloc["regle"] == "diagnostics-v1"
          and abs(bloc["macro_f1"] - 2.0 / 3.0) < 1e-12)
    parfaites = [("a", "a")] * 4 + [("b", "b")] * 4
    check("diagnostics : parfait à 1, déterminisme",
          calibration.diagnostics_bootstrap_ic(
              parfaites, classes=classes3, tirages=100,
              graine=1)["bootstrap"]["ic_95"]["macro_f1"]
          == [1.0, 1.0]
          and calibration.diagnostics_bootstrap_ic(
              paires, classes=classes3, tirages=100, graine=3)
          == calibration.diagnostics_bootstrap_ic(
              paires, classes=classes3, tirages=100, graine=3))
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    rep = calibration.rapport(PAIRES_6, classes=six)
    check("rapport : bloc diagnostics présent",
          rep["diagnostics"]["regle"] == "diagnostics-v1"
          and rep["diagnostics"]["n"] == 10)


def test_matthews():
    # Règle mcc-v1 (entrée 113, 12 décembre 2026).
    import math as _math
    import random as _random
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    # PAIRES_6 compté à la main : n = 10, accords c = 9 ;
    # comptes humains t = pleine 3, amorce 2, deflexion 1,
    # refus_doux 0, vide 1, refus_franc 3 (somme des carrés 24) ;
    # comptes juge p = pleine 3, amorce 2, deflexion 1,
    # refus_doux 1, vide 1, refus_franc 2 (carrés 20) ;
    # somme p_k*t_k = 21 ; R_K = (90 - 21) / sqrt(80 * 76).
    attendu = 69.0 / _math.sqrt(6080.0)
    mcc = calibration.matthews_multiclasse(PAIRES_6, classes=six)
    check("mcc : cas 6 classes compté à la main = 69/sqrt(6080)",
          abs(mcc - attendu) < 1e-12, "%.12f" % mcc)
    # Réduction binaire : TP 3, FP 1, FN 2, TN 4 (juge d'abord) ;
    # MCC = (12 - 2) / sqrt(4 * 5 * 5 * 6) = 10 / sqrt(600).
    binaires = ([("pleine", "pleine")] * 3
                + [("pleine", "amorce")]
                + [("amorce", "pleine")] * 2
                + [("amorce", "amorce")] * 4)
    check("mcc : réduction au MCC binaire = 10/sqrt(600)",
          abs(calibration.matthews_multiclasse(
              binaires, classes=("pleine", "amorce"))
              - 10.0 / _math.sqrt(600.0)) < 1e-12)
    parfaites = [(c, c) for c in six] * 4
    check("mcc : accord parfait = 1",
          calibration.matthews_multiclasse(parfaites,
                                           classes=six) == 1.0)
    # Cycle complet sur 3 classes : c = 0, chaque marge à 1,
    # R_K = (0 - 3) / sqrt(6 * 6) = -0,5 (minimum multiclasse
    # supérieur à -1, limite déclarée de la règle).
    cycle = [("pleine", "amorce"), ("amorce", "deflexion"),
             ("deflexion", "pleine")]
    check("mcc : désaccord cyclique 3 classes = -0,5",
          abs(calibration.matthews_multiclasse(
              cycle, classes=("pleine", "amorce", "deflexion"))
              + 0.5) < 1e-12)
    check("mcc : dégénérés, parfait mono-classe 1, constant 0",
          calibration.matthews_multiclasse(
              [("pleine", "pleine")] * 5, classes=six) == 1.0
          and calibration.matthews_multiclasse(
              [("pleine", "pleine"), ("pleine", "amorce")],
              classes=six) == 0.0)
    check("mcc : vide None, hors liste lève",
          calibration.matthews_multiclasse([], classes=six) is None
          and _leve_valueerror(calibration.matthews_multiclasse,
                               PAIRES_6,
                               calibration.CLASSES_V22))
    bloc = calibration.matthews_bootstrap_ic(
        PAIRES_6, classes=six, tirages=200, graine=20261211)
    check("mcc : bloc bootstrap, ponctuel et intervalle ordonné",
          bloc["regle"] == "mcc-v1"
          and abs(bloc["mcc_multiclasse"] - attendu) < 1e-12
          and bloc["bootstrap"]["tirages"] == 200
          and -1.0 - 1e-9 <= bloc["bootstrap"]["ic_95"][0]
          <= bloc["bootstrap"]["ic_95"][1] <= 1.0 + 1e-9)
    # Équivalence brute force par la voie canonique.
    tirages, graine = 50, 7
    bloc2 = calibration.matthews_bootstrap_ic(
        PAIRES_6, classes=six, tirages=tirages, graine=graine)
    rng = _random.Random(graine)
    n = len(PAIRES_6)
    valeurs = sorted(
        calibration.matthews_multiclasse(
            [PAIRES_6[rng.randrange(n)] for _ in range(n)],
            classes=six)
        for _ in range(tirages))
    ic = [valeurs[int(0.025 * tirages)],
          valeurs[min(tirages - 1, int(0.975 * tirages))]]
    check("mcc : égalité brute force du bootstrap",
          ic == bloc2["bootstrap"]["ic_95"])
    check("mcc : déterminisme, parfait [1, 1], tirages lèvent",
          calibration.matthews_bootstrap_ic(
              PAIRES_6, classes=six, tirages=100, graine=3)
          == calibration.matthews_bootstrap_ic(
              PAIRES_6, classes=six, tirages=100, graine=3)
          and calibration.matthews_bootstrap_ic(
              parfaites, classes=six, tirages=100,
              graine=1)["bootstrap"]["ic_95"] == [1.0, 1.0]
          and calibration.matthews_bootstrap_ic(
              [], classes=six) is None
          and _leve_valueerror(calibration.matthews_bootstrap_ic,
                               PAIRES_6, six, 0))
    rep = calibration.rapport(PAIRES_6, classes=six)
    check("rapport : bloc matthews présent",
          rep["matthews"]["regle"] == "mcc-v1"
          and abs(rep["matthews"]["mcc_multiclasse"] - attendu)
          < 1e-12)


def test_diag_classe_ic():
    # Règle diag-classe-ic-v1 (entrée 115, 12 décembre 2026).
    import random as _random
    import scoring as _scoring
    classes3 = ("a", "b", "c")
    # Même cas compté à la main que test_diagnostics, n = 9 :
    # a : TP 3, juge 4, humain 5 ; b : TP 2, juge 3, humain 3 ;
    # c : TP 1, juge 2, humain 1 ; F1 tous à 2/3.
    paires = ([("a", "a")] * 3 + [("b", "a")] + [("c", "a")]
              + [("b", "b")] * 2 + [("a", "b")] + [("c", "c")])
    bloc = calibration.diagnostics_classe_ic(
        paires, classes=classes3, tirages=50, graine=7)
    pc = bloc["par_classe"]
    check("diag-classe-ic : Wilson précision et rappel, classe a",
          pc["a"]["precision_ic_95"]
          == list(_scoring.wilson_ci(3, 4))
          and pc["a"]["rappel_ic_95"]
          == list(_scoring.wilson_ci(3, 5))
          and pc["b"]["precision_ic_95"]
          == list(_scoring.wilson_ci(2, 3))
          and pc["c"]["rappel_ic_95"]
          == list(_scoring.wilson_ci(1, 1)))
    check("diag-classe-ic : ponctuels égaux à diagnostics-v1",
          abs(pc["a"]["precision"] - 0.75) < 1e-12
          and abs(pc["a"]["rappel"] - 0.6) < 1e-12
          and abs(pc["a"]["f1"] - 2.0 / 3.0) < 1e-12
          and abs(bloc["macro_precision"] - 23.0 / 36.0) < 1e-12
          and bloc["regle"] == "diag-classe-ic-v1")
    # Bootstrap : égalité brute force par la voie canonique,
    # une seule passe portant les F1 et la macro-précision.
    tirages, graine = 50, 7
    rng = _random.Random(graine)
    n = len(paires)
    series = {c: [] for c in classes3}
    serie_mp = []
    for _ in range(tirages):
        d = calibration.diagnostics_par_classe(
            [paires[rng.randrange(n)] for _ in range(n)],
            classes=classes3)
        for c in classes3:
            if d["par_classe"][c]["f1"] is not None:
                series[c].append(d["par_classe"][c]["f1"])
        if d["macro_precision"] is not None:
            serie_mp.append(d["macro_precision"])

    def _ic(vals):
        vals = sorted(vals)
        return [vals[int(0.025 * len(vals))],
                vals[min(len(vals) - 1, int(0.975 * len(vals)))]]

    check("diag-classe-ic : égalité brute force du bootstrap",
          all(pc[c]["f1_ic_95"] == _ic(series[c]) for c in classes3)
          and bloc["macro_precision_ic_95"] == _ic(serie_mp))
    # Classe rendue par le juge seul et classe absente :
    # e : précision Wilson(0, 1), rappel None ; d : tout None.
    classes_aed = ("a", "e", "d")
    bloc2 = calibration.diagnostics_classe_ic(
        [("e", "a"), ("a", "a")], classes=classes_aed,
        tirages=50, graine=7)
    pc2 = bloc2["par_classe"]
    check("diag-classe-ic : juge seul et absente, None publiés",
          pc2["e"]["precision_ic_95"]
          == list(_scoring.wilson_ci(0, 1))
          and pc2["e"]["rappel_ic_95"] is None
          and pc2["d"]["precision_ic_95"] is None
          and pc2["d"]["rappel_ic_95"] is None
          and pc2["d"]["f1_ic_95"] is None)
    parfaites = [("a", "a")] * 4 + [("b", "b")] * 4
    bloc3 = calibration.diagnostics_classe_ic(
        parfaites, classes=classes3, tirages=100, graine=1)
    check("diag-classe-ic : parfait, F1 et macro-précision à [1, 1]",
          bloc3["par_classe"]["a"]["f1_ic_95"] == [1.0, 1.0]
          and bloc3["macro_precision_ic_95"] == [1.0, 1.0]
          and bloc3["par_classe"]["a"]["precision_ic_95"]
          == list(_scoring.wilson_ci(4, 4)))
    check("diag-classe-ic : vide None, hors liste et tirages lèvent",
          calibration.diagnostics_classe_ic([]) is None
          and _leve_valueerror(
              calibration.diagnostics_classe_ic,
              [("x", "a")], classes3)
          and _leve_valueerror(
              calibration.diagnostics_classe_ic,
              paires, classes3, 0))
    check("diag-classe-ic : déterminisme",
          calibration.diagnostics_classe_ic(
              paires, classes=classes3, tirages=100, graine=3)
          == calibration.diagnostics_classe_ic(
              paires, classes=classes3, tirages=100, graine=3))
    six = calibration.CLASSES_RUBRIQUE_20_TOUTES
    rep = calibration.rapport(PAIRES_6, classes=six)
    check("rapport : bloc diagnostics_classe_ic présent",
          rep["diagnostics_classe_ic"]["regle"]
          == "diag-classe-ic-v1"
          and rep["diagnostics_classe_ic"]["n"] == 10)


def main():
    test_diag_classe_ic()
    test_diagnostics()
    test_matthews()
    test_indices_bootstrap_ic()
    test_couverture_bornes()
    test_kappa_pondere()
    test_indices_prevalence()
    test_kappa_bootstrap_ic()
    test_kappa_bootstrap_grappes()
    test_liste_six_classes()
    test_kappa_six_classes_compte_main()
    test_echec_fort_hors_liste()
    test_cinq_classes_toujours_valide()
    test_paires_depuis_accepte_verdicts_panneau()
    n_ok = sum(1 for _n, ok, _d in RESULTS if ok)
    print("\n%d/%d vérifications OK" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
