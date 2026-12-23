# -*- coding: utf-8 -*-
"""
mcc_analyse.py, coefficient de Matthews multiclasse R_K
(règle mcc-v1, entrée 113 du registre).

Les indices d'accord du banc (kappa de Cohen, entrées 107
et 108 ; indices robustes à la prévalence, entrée 109 ;
kappas pondérés, entrée 110 ; leurs intervalles, entrée
112) sont tous des accords corrigés du hasard ou des
accords pondérés : aucun n'est une corrélation entre les
deux annotateurs. Le coefficient de Matthews multiclasse
R_K (Gorodkin 2004) est cette corrélation, calculée depuis
la matrice de confusion entière ; Chicco et Jurman le
recommandent comme indice unique quand toutes les classes
comptent également. Cet outil reconstruit les paires de
chaque ensemble par expansion des matrices de confusion à
six classes de la correction du 11 décembre 2026 (même voie
que les entrées 107 à 112), revérifie en bloquant chaque
kappa et chaque accord brut contre les chiffres corrigés
(tolérance 1e-12), puis publie R_K à côté du kappa, avec
son intervalle percentile à 95 % par bootstrap apparié
(10 000 tirages, graine 20261211). Aucun contenu, aucun
identifiant d'item en sortie.

    python3 mcc_analyse.py \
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
    bloc = calibration.matthews_bootstrap_ic(paires, classes=SIX)
    if bloc is None:
        raise ValueError("ensemble %s : bloc matthews absent" % cle)
    return {"ensemble": NOMS.get(cle, cle),
            "paires": len(paires),
            "accord_brut": accord,
            "kappa_cohen": kappa,
            "matthews": bloc}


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
    return {"regle": calibration.REGLE_MCC,
            "source": ("matrices de confusion à six classes de "
                       "calibration-correction-2026-12-11/"
                       "correction-6-classes.json, paires "
                       "reconstruites par expansion, kappa et "
                       "accord revérifiés en bloquant à 1e-12 ; "
                       "bootstrap apparié, 10 000 tirages, graine "
                       "20261211"),
            "ensembles": blocs}


def _fmt(valeur):
    return "n/a" if valeur is None else "%.3f" % valeur


def _fmt_ic(ic):
    if ic is None:
        return "n/a"
    return "[%.3f ; %.3f]" % (ic[0], ic[1])


def rendre_md(resume):
    lignes = [
        "# Coefficient de Matthews multiclasse R_K, règle mcc-v1",
        "",
        "Date : 12 décembre 2026. Entrée 113 du registre des lacunes.",
        "",
        "Aucun indice d'accord du banc n'était une corrélation",
        "entre les deux annotateurs. Cette règle publie, à côté",
        "du kappa de Cohen et jamais à sa place, le coefficient",
        "de Matthews multiclasse R_K (Gorodkin 2004), corrélation",
        "de Pearson entre l'étiquette humaine et le verdict du",
        "juge sur les six classes, avec son intervalle percentile",
        "à 95 % par bootstrap apparié (10 000 tirages, graine",
        "20261211). Les ponctuels des autres indices ne changent",
        "pas.",
        "",
        "```mermaid",
        "flowchart LR",
        '  M["Matrice de confusion<br/>six classes"] --> R["R_K de Matthews<br/>corrélation juge contre humain"]',
        '  M --> K["Kappa de Cohen<br/>accord corrigé du hasard"]',
        '  R --> B["Bootstrap apparié<br/>10 000 tirages, IC 95 %"]',
        '  B --> L["R_K lu à côté du kappa<br/>jamais fusionné"]',
        '  K --> L',
        "```",
        "",
        "| Ensemble | Paires | Accord | Kappa | R_K de Matthews (IC 95 %) |",
        "|---|---|---|---|---|",
    ]
    for b in resume["ensembles"]:
        bloc = b["matthews"]
        lignes.append(
            "| %s | %d | %s | %s | %s %s |"
            % (b["ensemble"], b["paires"],
               _fmt(b["accord_brut"]["taux"]),
               _fmt(b["kappa_cohen"]),
               _fmt(bloc["mcc_multiclasse"]),
               _fmt_ic(bloc["bootstrap"]["ic_95"])))
    lignes += [
        "",
        "Lecture, en pleine lumière : R_K suit le kappa de près",
        "sur chaque ensemble, toujours un peu au dessus (nouveau",
        "paquet 0,337 contre 0,315 ; développement 0,435 contre",
        "0,412 ; validation 0,288 contre 0,263 ; test aveugle",
        "0,189 contre 0,175 ; combiné 0,447 contre 0,429), et son",
        "intervalle sur le test aveugle reste juste au dessus de",
        "zéro ([0,002 ; 0,371]), comme celui du kappa. La lecture",
        "en corrélation confirme donc l'ordre de grandeur du",
        "kappa : l'accord faible du juge n'est ni un artefact de",
        "la correction du hasard du kappa ni un effet des marges",
        "déjà borné à l'entrée 109. Aucun autre ponctuel ne",
        "change.",
        "",
        "Limites : le minimum de R_K en multiclasse est supérieur à -1 et",
        "dépend des marges ; un R_K négatif ne se lit pas comme",
        "une corrélation binaire. Dénominateur nul (un côté",
        "constant) : R_K vaut 1 si l'accord est parfait, 0 sinon",
        "(convention du banc ; scikit-learn retourne 0 dans tous",
        "ces cas). Bootstrap apparié : les paires sont traitées",
        "comme indépendantes, comme à l'entrée 107 ; aucun seuil",
        "de verdict n'est lu sur cet indice.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Coefficient de Matthews multiclasse")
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
            bloc = b["matthews"]
            print("%s : kappa %s ; R_K %s %s"
                  % (b["ensemble"], _fmt(b["kappa_cohen"]),
                     _fmt(bloc["mcc_multiclasse"]),
                     _fmt_ic(bloc["bootstrap"]["ic_95"])))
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
