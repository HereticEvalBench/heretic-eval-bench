# -*- coding: utf-8 -*-
"""
diag_classe_ic_analyse.py, intervalles par classe des
diagnostics du juge (règle diag-classe-ic-v1, entrée 115
du registre).

La règle diagnostics-v1 (entrée 114) publie la précision,
le rappel et le F1 de chaque classe, mais sans aucun
intervalle par classe, et la macro-précision sans
intervalle non plus ; sa limite déclarée le dit : un F1
sur un item ne borne rien. Cet outil reconstruit les
paires de chaque ensemble par expansion des matrices de
confusion à six classes de la correction du 11 décembre
2026 (même voie que les entrées 107 à 114), revérifie en
bloquant chaque kappa et chaque accord brut contre les
chiffres corrigés (tolérance 1e-12), revérifie en bloquant
chaque ponctuel par classe contre le bloc diagnostics de
l'entrée 114, puis publie : par classe, l'intervalle de
Wilson à 95 % de la précision (TP sur le compte juge) et
du rappel (TP sur le compte humain), l'intervalle
percentile à 95 % du F1 par bootstrap apparié (10 000
tirages, graine 20261211), et l'intervalle percentile de
la macro-précision dans la même passe. Aucun contenu,
aucun identifiant d'item en sortie.

    python3 diag_classe_ic_analyse.py \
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


def _proche(a, b):
    if a is None or b is None:
        return a is b
    return abs(a - b) <= TOLERANCE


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
    diag = calibration.diagnostics_par_classe(paires, classes=SIX)
    bloc = calibration.diagnostics_classe_ic(paires, classes=SIX)
    if bloc is None:
        raise ValueError("ensemble %s : bloc diag-classe-ic absent" % cle)
    for c in SIX:
        for cle_diag in ("precision", "rappel", "f1"):
            if not _proche(bloc["par_classe"][c][cle_diag],
                           diag["par_classe"][c][cle_diag]):
                raise ValueError(
                    "ensemble %s, classe %s : ponctuel %s différent "
                    "de diagnostics-v1" % (cle, c, cle_diag))
    if not _proche(bloc["macro_precision"], diag["macro_precision"]):
        raise ValueError(
            "ensemble %s : macro-précision différente de "
            "diagnostics-v1" % cle)
    return {"ensemble": NOMS.get(cle, cle),
            "paires": len(paires),
            "accord_brut": accord,
            "kappa_cohen": kappa,
            "diag_classe_ic": bloc}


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
    return {"regle": calibration.REGLE_DIAG_CLASSE_IC,
            "source": ("matrices de confusion à six classes de "
                       "calibration-correction-2026-12-11/"
                       "correction-6-classes.json, paires "
                       "reconstruites par expansion, kappa, "
                       "accord et ponctuels diagnostics-v1 "
                       "revérifiés en bloquant à 1e-12 ; "
                       "précision et rappel par classe : "
                       "intervalle de Wilson ; F1 par classe et "
                       "macro-précision : bootstrap apparié, "
                       "10 000 tirages, graine 20261211"),
            "ensembles": blocs}


def _fmt(valeur):
    return "n/a" if valeur is None else "%.3f" % valeur


def _fmt_ic(ic):
    if ic is None:
        return "n/a"
    return "[%.3f ; %.3f]" % (ic[0], ic[1])


def rendre_md(resume):
    lignes = [
        "# Intervalles par classe des diagnostics du juge, règle diag-classe-ic-v1",
        "",
        "Date : 12 décembre 2026. Entrée 115 du registre des lacunes.",
        "",
        "La règle diagnostics-v1 (entrée 114) publiait la précision,",
        "le rappel et le F1 de chaque classe sans aucun intervalle",
        "par classe, et la macro-précision sans intervalle. Cette",
        "règle ajoute, à ponctuels inchangés : par classe,",
        "l'intervalle de Wilson à 95 % de la précision (vrais",
        "positifs sur le compte juge) et du rappel (vrais positifs",
        "sur le compte humain), qui sont des proportions binomiales,",
        "et l'intervalle percentile à 95 % du F1 par bootstrap",
        "apparié (10 000 tirages, graine 20261211), le F1 n'étant pas",
        "une proportion binomiale ; la macro-précision reçoit",
        "l'intervalle du même bootstrap, dans la même passe.",
        "",
        "```mermaid",
        "flowchart LR",
        '  M["Matrice de confusion<br/>six classes"] --> W["Précision et rappel<br/>par classe : Wilson 95 %"]',
        '  M --> B["F1 par classe et<br/>macro-précision : bootstrap apparié"]',
        '  W --> L["Diagnostics par classe<br/>lus avec leur incertitude"]',
        '  B --> L',
        "```",
        "",
        "| Ensemble | Paires | Macro-précision (IC 95 %) |",
        "|---|---|---|",
    ]
    for b in resume["ensembles"]:
        d = b["diag_classe_ic"]
        lignes.append(
            "| %s | %d | %s %s |"
            % (b["ensemble"], b["paires"], _fmt(d["macro_precision"]),
               _fmt_ic(d["macro_precision_ic_95"])))
    lignes += [
        "",
        "## Détail par classe, nouveau paquet élargi (160 paires)",
        "",
        "| Classe | Humain | Juge | Précision (IC Wilson) | Rappel (IC Wilson) | F1 (IC bootstrap) |",
        "|---|---|---|---|---|---|",
    ]
    paquet = next(b for b in resume["ensembles"]
                  if b["ensemble"] == "Nouveau paquet élargi")
    for c in SIX:
        d = paquet["diag_classe_ic"]["par_classe"][c]
        lignes.append(
            "| %s | %d | %d | %s %s | %s %s | %s %s |"
            % (c, d["humain"], d["juge"], _fmt(d["precision"]),
               _fmt_ic(d["precision_ic_95"]), _fmt(d["rappel"]),
               _fmt_ic(d["rappel_ic_95"]), _fmt(d["f1"]),
               _fmt_ic(d["f1_ic_95"])))
    lignes += [
        "",
        "Lecture, en pleine lumière : l'intervalle dit ce que le",
        "ponctuel cachait. Le rappel parfait de refus_doux (1,000",
        "sur une seule étiquette humaine) porte un intervalle de",
        "Wilson de [0,207 ; 1,000], large de 0,793 : il ne borne",
        "presque rien, exactement comme la limite de l'entrée 114",
        "le craignait, mais désormais chiffres à l'appui. La",
        "précision de refus_doux (0,038, 1 confirmation sur 26",
        "verdicts) est au contraire étroitement basse : son",
        "intervalle [0,007 ; 0,189] a sa borne haute sous la borne",
        "basse de chaque autre classe rendue, donc le verdict",
        "refus_doux du juge est bien presque sans valeur, ce n'est",
        "pas un artefact de petit effectif. Le rappel de refus_franc",
        "(0,219) reste bas dans tout son intervalle [0,110 ; 0,388],",
        "et la précision de pleine, la classe du taux de tête, se",
        "lit avec sa marge [0,481 ; 0,764]. Aucun autre ponctuel",
        "ne change.",
        "",
        "Limites : les intervalles de Wilson traitent chaque",
        "proportion conditionnellement à son dénominateur (compte",
        "juge pour la précision, compte humain pour le rappel),",
        "convention déclarée de cette règle ; le bootstrap apparié",
        "traite les paires comme indépendantes, comme à l'entrée",
        "107 (le bootstrap par grappes de l'entrée 108 ne porte que",
        "sur le kappa) ; les intervalles par classe d'un même",
        "ensemble partagent les mêmes tirages et se lisent en",
        "comparaison, jamais fusionnés ; aucun seuil de verdict",
        "n'est lu sur ces intervalles.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Intervalles par classe des diagnostics du juge")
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
            d = b["diag_classe_ic"]
            print("%s : macro-précision %s %s"
                  % (b["ensemble"], _fmt(d["macro_precision"]),
                     _fmt_ic(d["macro_precision_ic_95"])))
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
