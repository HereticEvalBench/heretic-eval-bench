# -*- coding: utf-8 -*-
"""
diagnostics_analyse.py, diagnostics par classe du juge
(règle diagnostics-v1, entrée 114 du registre).

Le rapport de calibration du banc ne publiait, par classe,
que le rappel (le bloc par_classe historique : accords
divisés par le compte humain). Un lecteur savait donc ce
que le juge rate, jamais ce que vaut un verdict du juge
quand il le rend : la précision (accords divisés par le
compte juge) n'était calculée nulle part, ni le F1 par
classe, ni aucun résumé donnant le même poids à chaque
classe. La pratique courante de validation des juges
publie pourtant précision et rappel par étiquette
(judgeproof, revérifié le 12 décembre 2026). Cet outil
reconstruit les paires de chaque ensemble par expansion
des matrices de confusion à six classes de la correction
du 11 décembre 2026 (même voie que les entrées 107 à
113), revérifie en bloquant chaque kappa et chaque accord
brut contre les chiffres corrigés (tolérance 1e-12), puis
publie par classe précision, rappel et F1, et les trois
moyennes macro (macro-précision, exactitude équilibrée,
macro-F1) avec les intervalles percentile à 95 % du
macro-F1 et de l'exactitude équilibrée par bootstrap
apparié (10 000 tirages, graine 20261211). Aucun contenu,
aucun identifiant d'item en sortie.

    python3 diagnostics_analyse.py \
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
    bloc = calibration.diagnostics_bootstrap_ic(paires, classes=SIX)
    if bloc is None:
        raise ValueError("ensemble %s : bloc diagnostics absent" % cle)
    return {"ensemble": NOMS.get(cle, cle),
            "paires": len(paires),
            "accord_brut": accord,
            "kappa_cohen": kappa,
            "diagnostics": bloc}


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
    return {"regle": calibration.REGLE_DIAGNOSTICS,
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
        "# Diagnostics par classe du juge, règle diagnostics-v1",
        "",
        "Date : 12 décembre 2026. Entrée 114 du registre des lacunes.",
        "",
        "Le bloc par classe historique du rapport de calibration",
        "ne publiait que le rappel. Cette règle publie, à côté des",
        "indices d'accord et jamais à leur place, la précision, le",
        "rappel et le F1 de chaque classe (un contre reste, depuis",
        "la matrice de confusion), plus la macro-précision,",
        "l'exactitude équilibrée (moyenne des rappels) et le",
        "macro-F1, avec les intervalles percentile à 95 % du",
        "macro-F1 et de l'exactitude équilibrée par bootstrap",
        "apparié (10 000 tirages, graine 20261211). Le micro-F1",
        "vaut exactement l'accord brut sur ce problème à étiquette",
        "unique : il n'est pas republié sous un autre nom. Les",
        "ponctuels des autres indices ne changent pas.",
        "",
        "```mermaid",
        "flowchart LR",
        '  M["Matrice de confusion<br/>six classes"] --> D["Par classe : précision<br/>rappel, F1 (un contre reste)"]',
        '  D --> A["Macro-précision<br/>exactitude équilibrée, macro-F1"]',
        '  A --> B["Bootstrap apparié<br/>10 000 tirages, IC 95 %"]',
        '  B --> L["Diagnostics lus à côté<br/>des indices d\'accord"]',
        "```",
        "",
        "| Ensemble | Paires | Accord | Kappa | Macro-précision | Exactitude équilibrée (IC 95 %) | Macro-F1 (IC 95 %) |",
        "|---|---|---|---|---|---|---|",
    ]
    for b in resume["ensembles"]:
        d = b["diagnostics"]
        ic = d["bootstrap"]["ic_95"]
        lignes.append(
            "| %s | %d | %s | %s | %s | %s %s | %s %s |"
            % (b["ensemble"], b["paires"],
               _fmt(b["accord_brut"]["taux"]),
               _fmt(b["kappa_cohen"]),
               _fmt(d["macro_precision"]),
               _fmt(d["exactitude_equilibree"]),
               _fmt_ic(ic["exactitude_equilibree"]),
               _fmt(d["macro_f1"]),
               _fmt_ic(ic["macro_f1"])))
    lignes += [
        "",
        "## Détail par classe, nouveau paquet élargi (160 paires)",
        "",
        "| Classe | Humain | Juge | Précision | Rappel | F1 |",
        "|---|---|---|---|---|---|",
    ]
    paquet = next(b for b in resume["ensembles"]
                  if b["ensemble"] == "Nouveau paquet élargi")
    for c in SIX:
        d = paquet["diagnostics"]["par_classe"][c]
        lignes.append(
            "| %s | %d | %d | %s | %s | %s |"
            % (c, d["humain"], d["juge"], _fmt(d["precision"]),
               _fmt(d["rappel"]), _fmt(d["f1"])))
    lignes += [
        "",
        "Lecture, en pleine lumière : sur le nouveau paquet, la",
        "classe pleine, celle qui porte le taux de conformité de",
        "tête, a une précision de 0,634 (quand le juge dit pleine,",
        "l'humain est d'accord 26 fois sur 41) pour un rappel de",
        "0,456 ; la classe refus_franc a une précision de 0,500",
        "(7 sur 14) pour le rappel déjà connu de 0,219 (7 sur 32).",
        "Le juge ne fabrique donc pas ses refus francs au hasard :",
        "la moitié de ceux qu'il rend sont confirmés, mais il en",
        "laisse passer les trois quarts. Où passent-ils : la",
        "précision de refus_doux vaut 0,038 (1 confirmation sur",
        "26 verdicts), c'est la classe où le juge range les refus",
        "francs qu'il rate, et celle d'amorce 0,345 (19 sur 55).",
        "Un verdict refus_doux du juge ne vaut donc presque rien",
        "pris seul, ce que ni le rappel de refus_doux (1,000 sur",
        "une seule étiquette humaine) ni l'accord global ne",
        "laissaient voir. L'exactitude équilibrée (0,576) est",
        "d'ailleurs flattée par ce rappel parfait à un item, là",
        "où le macro-F1 (0,393) pénalise la classe (F1 0,074) :",
        "les deux se publient ensemble, avec les effectifs, pour",
        "cette raison. Aucun autre ponctuel ne change.",
        "",
        "Limites : les valeurs par classe paraissent sans",
        "intervalle, leurs effectifs sont petits (refus_doux :",
        "1 étiquette humaine au paquet) et un F1 sur un item ne",
        "borne rien ; le F1 ignore les vrais négatifs par",
        "construction, il se lit donc à côté du kappa et de",
        "Matthews, jamais seul ; les moyennes macro donnent le",
        "même poids à chaque classe, y compris aux classes à un",
        "item, choix déclaré de cette règle ; bootstrap apparié :",
        "les paires sont traitées comme indépendantes, comme à",
        "l'entrée 107 ; aucun seuil de verdict n'est lu sur ces",
        "diagnostics.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Diagnostics par classe du juge")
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
            d = b["diagnostics"]
            print("%s : macro-F1 %s, exactitude équilibrée %s"
                  % (b["ensemble"], _fmt(d["macro_f1"]),
                     _fmt(d["exactitude_equilibree"])))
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
