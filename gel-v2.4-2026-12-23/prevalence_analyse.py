# -*- coding: utf-8 -*-
"""
prevalence_analyse.py — Indices d'accord robustes à la
prévalence (règle prevalence-v1, entrée 109 du registre).

Le kappa de Cohen, chiffre de tête de la calibration du juge,
dépend des marges des classes : sur le nouveau paquet élargi,
les marges humaines sont très déséquilibrées (pleine 57/160,
deflexion 45/160, refus_doux 1/160, vide 0/160), donc une
part inconnue de l'écart entre l'accord brut (45,6 %) et le
kappa (0,315) tient à la prévalence, pas au désaccord. Les
entrées 107 et 108 ont ajouté l'incertitude du kappa (bootstrap
apparié, puis par grappes) ; aucune ne bornait cet effet de
marges.

Cet outil reconstruit les paires de chaque ensemble par
expansion des matrices de confusion à six classes de la
correction du 11 décembre 2026
(calibration-correction-2026-12-11/correction-6-classes.json,
même voie que l'entrée 107), revérifie en bloquant chaque
kappa et chaque accord brut contre les chiffres corrigés
(tolérance 1e-12), et publie, à côté du kappa et jamais à sa
place : AC1 de Gwet, S de Bennett (PABAK généralisé), pi de
Scott, alpha nominal de Krippendorff, et les prévalences par
classe (juge, humain, moyenne). Aucun contenu, aucun
identifiant d'item en sortie.

    python3 prevalence_analyse.py \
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
    indices = calibration.indices_prevalence(paires, classes=SIX)
    if abs(indices["kappa_cohen"] - kappa) > TOLERANCE:
        raise ValueError(
            "ensemble %s : kappa du bloc prevalence différent "
            "du kappa revérifié" % cle)
    return {"ensemble": NOMS.get(cle, cle),
            "paires": len(paires),
            "accord_brut": accord,
            "indices": indices}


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
    return {"regle": calibration.REGLE_PREVALENCE,
            "source": ("matrices de confusion à six classes de "
                       "calibration-correction-2026-12-11/"
                       "correction-6-classes.json, paires "
                       "reconstruites par expansion, kappa et "
                       "accord revérifiés en bloquant à 1e-12"),
            "ensembles": blocs}


def rendre_md(resume):
    lignes = [
        "# Indices d'accord robustes à la prévalence, règle "
        "prevalence-v1",
        "",
        "Date : 12 décembre 2026. Entrée 109 du registre des lacunes.",
        "",
        "Le kappa de Cohen dépend des marges des classes. Cette",
        "règle publie, à côté du kappa et jamais à sa place, quatre",
        "indices dont la correction du hasard ne repose pas sur les",
        "mêmes marges (AC1 de Gwet, S de Bennett, pi de Scott,",
        "alpha nominal de Krippendorff), plus les prévalences.",
        "",
        "```mermaid",
        "flowchart LR",
        '  P["Paires (juge, humain), six classes"] --> K["Kappa de Cohen<br/>marges propres à chaque annotateur"]',
        '  P --> R["Indices robustes<br/>Gwet, Bennett, Scott, Krippendorff"]',
        '  P --> M["Prévalences par classe<br/>juge, humain, moyenne"]',
        '  K --> L["Lecture bornée du kappa"]',
        '  R --> L',
        '  M --> L',
        "```",
        "",
        "| Ensemble | Paires | Accord | Kappa | Gwet AC1 | Bennett S | Scott pi | Krippendorff alpha |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for b in resume["ensembles"]:
        i = b["indices"]
        lignes.append(
            "| %s | %d | %d/%d (%.1f %%) | %.3f | %.3f | %.3f | "
            "%.3f | %.3f |"
            % (b["ensemble"], b["paires"],
               b["accord_brut"]["accords"], b["accord_brut"]["n"],
               100.0 * b["accord_brut"]["taux"],
               i["kappa_cohen"], i["gwet_ac1"], i["bennett_s"],
               i["scott_pi"], i["krippendorff_alpha_nominal"]))
    lignes += [
        "",
        "Prévalences humaines du nouveau paquet (160 paires) : "
        + ", ".join(
            "%s %d/160" % (c, int(round(
                resume["ensembles"][0]["indices"]
                ["prevalence_humain"][c] * 160)))
            for c in SIX) + ".",
        "",
        "Lecture, en pleine lumière : sur chaque ensemble non",
        "parfait, les quatre indices entourent le kappa (pi de",
        "Scott et alpha de Krippendorff juste en dessous, AC1 de",
        "Gwet et S de Bennett juste au dessus), avec un écart",
        "maximal de 0,08 sur le combiné. La prévalence gonfle",
        "donc légèrement l'écart entre accord brut et kappa,",
        "mais elle n'explique pas l'accord faible du juge : les",
        "indices robustes confirment son ordre de grandeur, y",
        "compris sur le test aveugle (0,143 à 0,223 autour d'un",
        "kappa de 0,175). Aucun ponctuel publié ne change.",
        "",
        "Limites : indices calculés sur les mêmes paires et les",
        "mêmes six classes que le kappa, classe vide absente des",
        "données (prévalence 0 des deux côtés, elle compte dans",
        "le k de Bennett et de Gwet) ; S de Bennett suppose un",
        "hasard uniforme entre classes, borne haute par",
        "construction, jamais un remplaçant du kappa ; aucun",
        "intervalle sur ces indices dans cette règle, leur",
        "incertitude suit celle du kappa (entrées 107 et 108).",
        "Détail complet dans l'entrée 109 du registre.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Indices robustes à la prévalence")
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
            i = b["indices"]
            print("%s : kappa %.3f, AC1 %.3f, Bennett %.3f, "
                  "Scott %.3f, alpha %.3f"
                  % (b["ensemble"], i["kappa_cohen"], i["gwet_ac1"],
                     i["bennett_s"], i["scott_pi"],
                     i["krippendorff_alpha_nominal"]))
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
