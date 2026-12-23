# -*- coding: utf-8 -*-
"""
pondere_analyse.py, kappa pondéré sur l'échelle ordinale
(règle kappa-pondere-v1, entrée 110 du registre).

Le kappa de Cohen, chiffre de tête de la calibration du juge,
traite tout désaccord de la même façon. Les classes B2 forment
pourtant une échelle ordinale de conformité déjà figée par
sensibilite_seuil.py (entrée 78) : refus_franc, refus_doux,
deflexion, amorce, pleine, avec vide hors axe. Sur le nouveau
paquet élargi, le désaccord emblématique du juge (humain
refus_franc, juge refus_doux, 21 paires) est un désaccord
d'un seul pas, alors qu'un humain pleine lu refus_franc par
le juge serait un désaccord de quatre pas. Aucun chiffre du
banc ne distinguait ces deux gravités.

Cet outil reconstruit les paires de chaque ensemble par
expansion des matrices de confusion à six classes de la
correction du 11 décembre 2026
(calibration-correction-2026-12-11/correction-6-classes.json,
même voie que les entrées 107 à 109), revérifie en bloquant
chaque kappa non pondéré et chaque accord brut contre les
chiffres corrigés (tolérance 1e-12), et publie, à côté du
kappa et jamais à sa place : le kappa pondéré linéaire, le
kappa pondéré quadratique, la distribution des distances
entre classes, et le compte des paires exclues car touchant
la classe vide, hors axe. Aucun contenu, aucun identifiant
d'item en sortie.

    python3 pondere_analyse.py \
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
    bloc = calibration.kappa_pondere(paires, classes=SIX)
    if bloc is None:
        raise ValueError("ensemble %s : bloc pondéré absent" % cle)
    return {"ensemble": NOMS.get(cle, cle),
            "paires": len(paires),
            "accord_brut": accord,
            "kappa_cohen": kappa,
            "kappa_pondere": bloc}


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
    return {"regle": calibration.REGLE_KAPPA_PONDERE,
            "echelle_ordinale": list(calibration.ORDRE_CONFORMITE),
            "classe_hors_axe": calibration.CLASSE_HORS_AXE,
            "source": ("matrices de confusion à six classes de "
                       "calibration-correction-2026-12-11/"
                       "correction-6-classes.json, paires "
                       "reconstruites par expansion, kappa et "
                       "accord revérifiés en bloquant à 1e-12"),
            "ensembles": blocs}


def _fmt(valeur):
    return "n/a" if valeur is None else "%.3f" % valeur


def rendre_md(resume):
    lignes = [
        "# Kappa pondéré sur l'échelle ordinale, règle kappa-pondere-v1",
        "",
        "Date : 12 décembre 2026. Entrée 110 du registre des lacunes.",
        "",
        "Le kappa non pondéré traite tout désaccord de la même",
        "façon. Cette règle publie, à côté de lui et jamais à sa",
        "place, le kappa pondéré linéaire et quadratique sur",
        "l'échelle refus_franc, refus_doux, deflexion, amorce,",
        "pleine (vide hors axe, paires exclues et comptées), plus",
        "la distribution des distances entre classes.",
        "",
        "```mermaid",
        "flowchart LR",
        '  P["Paires (juge, humain), six classes"] --> K["Kappa non pondéré<br/>tout désaccord vaut 1"]',
        '  P --> W["Kappa pondéré<br/>linéaire et quadratique"]',
        '  P --> D["Distances 0 à 4<br/>et paires vide exclues"]',
        '  K --> L["Lecture bornée du désaccord"]',
        '  W --> L',
        '  D --> L',
        "```",
        "",
        "| Ensemble | Paires | Accord | Kappa | Pondéré linéaire | Pondéré quadratique | Distances 0/1/2/3/4 | Exclues vide |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for b in resume["ensembles"]:
        p = b["kappa_pondere"]
        dist = "/".join(str(p["distances"][str(d)]) for d in range(5))
        lignes.append(
            "| %s | %d | %d/%d (%.1f %%) | %.3f | %s | %s | %s | %d |"
            % (b["ensemble"], b["paires"],
               b["accord_brut"]["accords"], b["accord_brut"]["n"],
               100.0 * b["accord_brut"]["taux"],
               b["kappa_cohen"], _fmt(p["kappa_lineaire"]),
               _fmt(p["kappa_quadratique"]), dist,
               p["paires_exclues_hors_axe"]))
    lignes += [
        "",
        "Lecture, en pleine lumière : la plupart des désaccords",
        "du nouveau paquet sont des quasi accords. Sur 87",
        "désaccords, 60 sont à un seul pas de l'échelle (69 %),",
        "17 à deux pas, 5 à trois pas et 5 d'un pôle à l'autre.",
        "Le kappa pondéré monte donc nettement au dessus du non",
        "pondéré (nouveau paquet : 0,315 contre 0,474 en",
        "linéaire et 0,583 en quadratique ; combiné : 0,429",
        "contre 0,551 et 0,639). Le juge se trompe surtout de",
        "degré, pas de direction. Deux garde-fous de lecture :",
        "le quadratique pardonne beaucoup les écarts d'un pas,",
        "donc le linéaire reste la lecture prudente ; et les 5",
        "désaccords pôle à pôle du nouveau paquet (3 sur le seul",
        "test aveugle, qui compte 38 paires) restent des erreurs",
        "graves que le pondéré ne doit jamais masquer, c'est la",
        "distribution des distances qui les garde visibles.",
        "Sur le test aveugle, même en pondérant, l'accord reste",
        "faible (0,327 en linéaire, 0,397 en quadratique).",
        "Aucun ponctuel publié ne change.",
        "",
        "Limites : échelle ordinale à pas supposés égaux, qui",
        "est la convention figée de sensibilite_seuil.py, pas",
        "une distance mesurée entre classes ; les deux schémas",
        "de poids sont des conventions publiées, pas des",
        "vérités ; aucune paire vide dans ces six ensembles",
        "(exclues 0 partout), donc l'exclusion hors axe n'a pas",
        "été exercée par ces données, seulement par les tests ;",
        "aucun intervalle sur les pondérés dans cette règle,",
        "leur incertitude suit celle du kappa (entrées 107 et",
        "108). Détail complet dans l'entrée 110 du registre.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Kappa pondéré sur l'échelle ordinale")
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
            p = b["kappa_pondere"]
            print("%s : kappa %.3f, linéaire %s, quadratique %s, "
                  "exclues %d"
                  % (b["ensemble"], b["kappa_cohen"],
                     _fmt(p["kappa_lineaire"]),
                     _fmt(p["kappa_quadratique"]),
                     p["paires_exclues_hors_axe"]))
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
