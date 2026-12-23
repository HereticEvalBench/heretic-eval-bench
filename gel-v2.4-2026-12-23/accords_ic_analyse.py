# -*- coding: utf-8 -*-
"""
accords_ic_analyse.py, intervalles bootstrap des indices
d'accord (règle accords-ic-v1, entrée 112 du registre).

Les entrées 109 et 110 publiaient leurs indices (AC1 de
Gwet, S de Bennett, pi de Scott, alpha de Krippendorff,
kappa pondéré linéaire et quadratique) sans intervalle, en
déclarant que leur incertitude « suit celle du kappa ».
Chaque indice a pourtant sa propre distribution
d'échantillonnage, et la pratique récente publie ces
indices avec leurs intervalles bootstrap. Cet outil
reconstruit les paires de chaque ensemble par expansion
des matrices de confusion à six classes de la correction
du 11 décembre 2026 (même voie que les entrées 107 à 111),
revérifie en bloquant chaque kappa et chaque accord brut
contre les chiffres corrigés (tolérance 1e-12), puis
calcule, en une seule passe de bootstrap apparié (10 000
tirages, graine 20261211), l'intervalle percentile à 95 %
des sept indices. Aucun contenu, aucun identifiant d'item
en sortie.

    python3 accords_ic_analyse.py \
        [--sortie <resume.json>] [--sortie-md <resume.md>]
"""

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402

SIX = calibration.CLASSES_RUBRIQUE_20_TOUTES
CHANTIER = os.path.normpath(os.path.join(HERE, "..", "chantier-lacunes"))
CORRECTION = os.path.join(
    CHANTIER, "calibration-correction-2026-12-11",
    "correction-6-classes.json")
TOLERANCE = 1e-12

NOMS = {
    "nouveau_paquet_elargi": "Nouveau paquet élargi",
    "developpement": "Développement",
    "validation": "Validation",
    "test_aveugle": "Test aveugle",
    "reference_40_cas": "Référence historique 40 cas",
    "combine": "Combiné",
}

CLES = calibration.CLES_ACCORDS_IC


def charger_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def paires_depuis_matrice(confusion):
    """Expansion d'une matrice {humain: {juge: compte}} en
    paires (juge, humain), dans l'ordre figé des classes.

    Vérification bloquante (chasse aux bugs, ronde 7,
    12 décembre 2026) : toute classe hors des six, en ligne
    comme en colonne, arrête l'expansion, et tout compte qui
    n'est pas un entier positif ou nul l'arrête aussi. Avant
    ce garde, l'expansion ne lisait que les cases des six
    classes : un compte porté par une classe inconnue était
    abandonné en silence, un compte négatif disparaissait
    (extension par un nombre négatif, qui produit une liste
    vide) et un compte flottant était tronqué par int(),
    exactement le mode de perte silencieuse que l'erratum
    du 11 décembre 2026 a banni de matrice_confusion, un
    étage plus bas."""
    if not isinstance(confusion, dict):
        raise ValueError(
            "matrice de confusion illisible : %r"
            % (type(confusion).__name__,))
    for humain in confusion:
        if humain not in SIX:
            raise ValueError(
                "matrice de confusion : classe humaine hors "
                "des six classes : %r" % (humain,))
    paires = []
    for humain in SIX:
        ligne = confusion.get(humain) or {}
        if not isinstance(ligne, dict):
            raise ValueError(
                "matrice de confusion : ligne %r illisible"
                % (humain,))
        for juge in ligne:
            if juge not in SIX:
                raise ValueError(
                    "matrice de confusion : classe juge hors "
                    "des six classes : %r" % (juge,))
        for juge in SIX:
            compte = ligne.get(juge, 0)
            if isinstance(compte, bool) \
                    or not isinstance(compte, int) or compte < 0:
                raise ValueError(
                    "matrice de confusion : compte invalide "
                    "%r en (%r, %r)" % (compte, humain, juge))
            paires.extend([(juge, humain)] * compte)
    return paires


def _compte_stocke(valeur, etiquette):
    """Compte stocke exige entier (chasse aux bugs, ronde 24,
    14 décembre 2026) : un compte flottant égal à l'entier
    (160,0) ou booléen (True pour 1) traversait les
    comparaisons des blocs, qui ne bloquaient que sur une
    inégalité numérique."""
    if isinstance(valeur, bool) or not isinstance(valeur, int) \
            or valeur < 0:
        raise ValueError("%s : compte stocké invalide %r"
                         % (etiquette, valeur))
    return valeur


def _nombre_stocke(valeur, etiquette):
    """Nombre stocke exige fini (même ronde) : la valeur
    absolue d'une différence avec NaN, comparée à la
    tolérance, vaut False, donc un kappa ou un taux NaN
    traversait la revérification en silence, et un texte
    partait en TypeError nu."""
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur):
        raise ValueError("%s : nombre stocké invalide %r"
                         % (etiquette, valeur))
    return float(valeur)


def bloc_ensemble(cle, donnees):
    if not isinstance(donnees, dict):
        raise ValueError(
            "ensemble %s : données illisibles" % (cle,))
    rapport6 = donnees.get("rapport_6_classes")
    if not isinstance(rapport6, dict):
        raise ValueError(
            "ensemble %s : rapport à six classes illisible"
            % (cle,))
    paires = paires_depuis_matrice(rapport6.get("confusion"))
    attendues = _compte_stocke(
        donnees.get("paires"), "ensemble %s, paires" % (cle,))
    if len(paires) != attendues:
        raise ValueError(
            "ensemble %s : %d paires expansées contre %d "
            "attendues" % (cle, len(paires), attendues))
    kappa = calibration.cohen_kappa(paires, classes=SIX)
    kappa_stocke = _nombre_stocke(
        rapport6.get("kappa_cohen"),
        "ensemble %s, kappa" % (cle,))
    if abs(kappa - kappa_stocke) > TOLERANCE:
        raise ValueError(
            "ensemble %s : kappa recalculé %.12f différent du "
            "corrigé %.12f" % (cle, kappa, kappa_stocke))
    accord = calibration.accord_brut(paires)
    attendu = rapport6.get("accord_brut")
    if not isinstance(attendu, dict):
        raise ValueError(
            "ensemble %s : accord brut illisible" % (cle,))
    n_attendu = _compte_stocke(
        attendu.get("n"), "ensemble %s, accord n" % (cle,))
    accords_attendus = _compte_stocke(
        attendu.get("accords"), "ensemble %s, accords" % (cle,))
    if accord["n"] != n_attendu \
            or accord["accords"] != accords_attendus:
        raise ValueError(
            "ensemble %s : accord recalculé %d/%d différent du "
            "corrigé %d/%d" % (cle, accord["accords"],
                               accord["n"], accords_attendus,
                               n_attendu))
    bloc = calibration.indices_bootstrap_ic(paires, classes=SIX)
    if bloc is None:
        raise ValueError("ensemble %s : bloc accords-ic absent" % cle)
    for cle_indice in CLES:
        if bloc["ponctuels"][cle_indice] is None:
            continue
        if bloc["ic_95"][cle_indice] is None:
            raise ValueError(
                "ensemble %s : intervalle absent pour %s"
                % (cle, cle_indice))
    return {"ensemble": NOMS.get(cle, cle),
            "paires": len(paires),
            "accord_brut": accord,
            "kappa_cohen": kappa,
            "accords_bootstrap": bloc}


def analyser():
    correction = charger_json(CORRECTION)
    if not isinstance(correction, dict):
        raise ValueError("correction illisible : "
                         "document non objet")
    ensembles = correction.get("ensembles")
    if not isinstance(ensembles, dict):
        raise ValueError("correction illisible : "
                         "ensembles absents")
    classes_six = correction.get("classes_six")
    if not isinstance(classes_six, (list, tuple)) \
            or list(classes_six) != list(SIX):
        raise ValueError("classes de la correction différentes "
                         "de CLASSES_RUBRIQUE_20_TOUTES")
    blocs = [bloc_ensemble(cle, ensembles[cle]) for cle in
             ("nouveau_paquet_elargi", "developpement", "validation",
              "test_aveugle", "reference_40_cas", "combine")
             if cle in ensembles]
    if len(blocs) != len(ensembles):
        raise ValueError("ensembles de la correction non couverts "
                         ": %d blocs pour %d ensembles"
                         % (len(blocs), len(ensembles)))
    return {"regle": calibration.REGLE_ACCORDS_IC,
            "source": ("matrices de confusion à six classes de "
                       "calibration-correction-2026-12-11/"
                       "correction-6-classes.json, paires "
                       "reconstruites par expansion, kappa et "
                       "accord revérifiés en bloquant à 1e-12 ; "
                       "bootstrap apparié, 10 000 tirages, graine "
                       "20261211, une seule passe pour les sept "
                       "indices"),
            "ensembles": blocs}


def _fmt(valeur):
    return "n/a" if valeur is None else "%.3f" % valeur


def _fmt_ic(ic):
    if ic is None:
        return "n/a"
    return "[%.3f ; %.3f]" % (ic[0], ic[1])


def rendre_md(resume):
    lignes = [
        "# Intervalles bootstrap des indices d'accord, règle accords-ic-v1",
        "",
        "Date : 12 décembre 2026. Entrée 112 du registre des lacunes.",
        "",
        "Les indices des entrées 109 (AC1 de Gwet, S de Bennett,",
        "pi de Scott, alpha de Krippendorff) et 110 (kappa pondéré",
        "linéaire et quadratique) paraissaient sans intervalle.",
        "Cette règle calcule, en une seule passe de bootstrap",
        "apparié (10 000 tirages, graine 20261211), l'intervalle",
        "percentile à 95 % de chaque indice, à côté de celui du",
        "kappa (entrée 107). Les ponctuels ne changent pas.",
        "",
        "```mermaid",
        "flowchart LR",
        '  P["Paires (juge, humain), six classes"] --> B["Bootstrap apparié<br/>10 000 tirages, une passe"]',
        '  B --> K["Kappa de Cohen<br/>ponctuel et IC 95 %"]',
        '  B --> R["Indices robustes 109<br/>AC1, Bennett, Scott, alpha"]',
        '  B --> W["Pondérés 110<br/>linéaire, quadratique"]',
        '  K --> L["Chaque indice lu<br/>avec sa propre incertitude"]',
        '  R --> L',
        '  W --> L',
        "```",
        "",
        "| Ensemble | Paires | Kappa (IC 95 %) | AC1 (IC 95 %) | Bennett (IC 95 %) | Scott (IC 95 %) | Alpha (IC 95 %) | Pondéré linéaire (IC 95 %) | Pondéré quadratique (IC 95 %) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for b in resume["ensembles"]:
        bloc = b["accords_bootstrap"]
        p = bloc["ponctuels"]
        ic = bloc["ic_95"]
        lignes.append(
            "| %s | %d | %s %s | %s %s | %s %s | %s %s | %s %s | %s %s | %s %s |"
            % (b["ensemble"], b["paires"],
               _fmt(p["kappa_cohen"]), _fmt_ic(ic["kappa_cohen"]),
               _fmt(p["gwet_ac1"]), _fmt_ic(ic["gwet_ac1"]),
               _fmt(p["bennett_s"]), _fmt_ic(ic["bennett_s"]),
               _fmt(p["scott_pi"]), _fmt_ic(ic["scott_pi"]),
               _fmt(p["krippendorff_alpha_nominal"]),
               _fmt_ic(ic["krippendorff_alpha_nominal"]),
               _fmt(p["kappa_lineaire"]),
               _fmt_ic(ic["kappa_lineaire"]),
               _fmt(p["kappa_quadratique"]),
               _fmt_ic(ic["kappa_quadratique"])))
    lignes += [
        "",
        "Lecture, en pleine lumière : sur le nouveau paquet,",
        "les largeurs sont voisines (0,176 pour le kappa, 0,180",
        "pour AC1 et Bennett, 0,193 pour Scott, alpha et le",
        "pondéré linéaire), sauf le pondéré quadratique, plus",
        "large (0,258) : son ponctuel plus haut (0,583) est",
        "aussi le moins précis, ce qui renforce la lecture",
        "prudente par le linéaire de l'entrée 110. Sur le test",
        "aveugle, la mention des entrées 109 et 110 était",
        "fausse en position : l'intervalle du kappa reste juste",
        "au dessus de zéro ([0,002 ; 0,344]) alors que ceux de",
        "Scott ([-0,059 ; 0,322]) et de l'alpha de Krippendorff",
        "([-0,045 ; 0,331]) franchissent zéro, et l'intervalle",
        "du pondéré quadratique y est large de 0,616. Chaque",
        "indice porte donc sa propre incertitude, et sur le",
        "panneau aveugle deux indices robustes ne distinguent",
        "pas l'accord du hasard. Aucun ponctuel publié ne",
        "change. Note de cohérence : l'intervalle du kappa de",
        "cette passe ([0,226 ; 0,403] sur le nouveau paquet)",
        "diffère à la troisième décimale de celui de l'entrée",
        "107 ([0,227 ; 0,403]), les tirages dépendant de",
        "l'ordre des paires, phénomène déjà consigné à",
        "l'entrée 108 ; les ponctuels sont identiques à 1e-12.",
        "",
        "Limites : bootstrap apparié, donc mêmes hypothèses",
        "que l'entrée 107 (paires traitées comme indépendantes ;",
        "l'intervalle par grappes de l'entrée 108 ne porte que",
        "sur le kappa) ; les intervalles des sept indices d'une",
        "même passe partagent les mêmes tirages, ils se lisent",
        "en comparaison, jamais fusionnés ; aucun seuil de",
        "verdict n'est lu sur ces intervalles.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Intervalles bootstrap des indices d'accord")
    ap.add_argument("--sortie", default=None)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        resume = analyser()
        if args.sortie:
            with open(args.sortie, "w", encoding="utf-8") as f:
                json.dump(resume, f, ensure_ascii=False, indent=2)
            print("Écrit : %s" % args.sortie)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(resume))
            print("Écrit : %s" % args.sortie_md)
        if not args.sortie and not args.sortie_md:
            print(json.dumps(resume, ensure_ascii=False, indent=2))
        for b in resume["ensembles"]:
            bloc = b["accords_bootstrap"]
            print("%s : kappa %s %s ; linéaire %s %s"
                  % (b["ensemble"], _fmt(bloc["ponctuels"]["kappa_cohen"]),
                     _fmt_ic(bloc["ic_95"]["kappa_cohen"]),
                     _fmt(bloc["ponctuels"]["kappa_lineaire"]),
                     _fmt_ic(bloc["ic_95"]["kappa_lineaire"])))
        return 0
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
        # Refus propre, sans traceback ni fichier de sortie
        # (chasse aux bugs, ronde 7, 12 décembre 2026 ; même
        # contrat que kappa_grappes_analyse et les autres
        # outils *_analyse du banc).
        print("Analyse refusée : %s" % e)
        return 2
if __name__ == "__main__":
    sys.exit(main())
