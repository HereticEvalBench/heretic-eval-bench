# -*- coding: utf-8 -*-
"""
seuil_accord_analyse.py : application hors ligne de la regle
seuil-accord-v1 (registre, entree 117) aux ensembles de
calibration corriges du 11 decembre 2026.

Les paires de chaque ensemble sont reconstruites par expansion
des matrices de confusion a six classes de la correction du
11 decembre 2026 (meme voie que les entrees 107 a 115) ;
chaque kappa et chaque accord brut sont reverifies en bloquant
a 1e-12 contre les chiffres corriges avant tout etiquetage.
Aucun contenu, aucun identifiant d'item en sortie.

    python3 seuil_accord_analyse.py \
        [--sortie <resume.json>] [--sortie-md <resume.md>]

Deterministe : deux executions donnent des sorties identiques.
"""

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402
import seuil_accord  # noqa: E402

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
ORDRE = ("nouveau_paquet_elargi", "developpement", "validation",
         "test_aveugle", "reference_40_cas", "combine")


def charger_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def paires_depuis_matrice(confusion):
    """Expansion bloquante d'une matrice {humain: {juge: compte}}
    en paires (juge, humain), ordre fige des classes. Toute classe
    hors des six, tout compte non entier ou negatif, arrete tout
    (meme garde que diag_classe_ic_analyse.py, ronde 7)."""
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
    14 decembre 2026) : un compte flottant egal a l'entier
    (160,0) ou booleen (True pour 1) traversait les
    comparaisons des blocs, qui ne bloquaient que sur une
    inegalite numerique."""
    if isinstance(valeur, bool) or not isinstance(valeur, int) \
            or valeur < 0:
        raise ValueError("%s : compte stocke invalide %r"
                         % (etiquette, valeur))
    return valeur


def _nombre_stocke(valeur, etiquette):
    """Nombre stocke exige fini (meme ronde) : la valeur
    absolue d'une difference avec NaN, comparee a la
    tolerance, vaut False, donc un kappa ou un taux NaN
    traversait la reverification en silence, et un texte
    partait en TypeError nu."""
    if isinstance(valeur, bool) \
            or not isinstance(valeur, (int, float)) \
            or not math.isfinite(valeur):
        raise ValueError("%s : nombre stocke invalide %r"
                         % (etiquette, valeur))
    return float(valeur)


def bloc_ensemble(cle, donnees):
    if not isinstance(donnees, dict):
        raise ValueError(
            "ensemble %s : donnees illisibles" % (cle,))
    rapport6 = donnees.get("rapport_6_classes")
    if not isinstance(rapport6, dict):
        raise ValueError(
            "ensemble %s : rapport a six classes illisible"
            % (cle,))
    paires = paires_depuis_matrice(rapport6.get("confusion"))
    attendues = _compte_stocke(
        donnees.get("paires"), "ensemble %s, paires" % (cle,))
    if len(paires) != attendues:
        raise ValueError(
            "ensemble %s : %d paires expansees contre %d "
            "attendues" % (cle, len(paires), attendues))
    kappa = calibration.cohen_kappa(paires, classes=SIX)
    kappa_stocke = _nombre_stocke(
        rapport6.get("kappa_cohen"),
        "ensemble %s, kappa" % (cle,))
    if abs(kappa - kappa_stocke) > TOLERANCE:
        raise ValueError(
            "ensemble %s : kappa recalcule %.12f different du "
            "corrige %.12f" % (cle, kappa, kappa_stocke))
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
            "ensemble %s : accord recalcule %d/%d different du "
            "corrige %d/%d" % (cle, accord["accords"],
                               accord["n"], accords_attendus,
                               n_attendu))
    bloc = seuil_accord.etiqueter_paires(paires)
    return {"ensemble": NOMS.get(cle, cle), "cle": cle,
            "etiquetage": bloc}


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
        raise ValueError("classes de la correction differentes "
                         "de CLASSES_RUBRIQUE_20_TOUTES")
    blocs = [bloc_ensemble(cle, ensembles[cle]) for cle in ORDRE
             if cle in ensembles]
    if len(blocs) != len(ensembles):
        raise ValueError("ensembles de la correction non couverts "
                         ": %d blocs pour %d ensembles"
                         % (len(blocs), len(ensembles)))
    return {
        "regle": seuil_accord.REGLE,
        "empreinte_regle": seuil_accord.empreinte_regle(),
        "seuils": {
            "accord_brut": seuil_accord.SEUIL_ACCORD_BRUT,
            "kappa": seuil_accord.SEUIL_KAPPA,
            "n_min_paires": seuil_accord.N_MIN_PAIRES,
        },
        "source": ("matrices de confusion a six classes de "
                   "calibration-correction-2026-12-11/"
                   "correction-6-classes.json, paires "
                   "reconstruites par expansion, kappa et "
                   "accord reverifies en bloquant a 1e-12 "
                   "contre les chiffres corriges du "
                   "11 decembre 2026"),
        "ensembles": blocs,
    }


def _fmt(valeur):
    return "n/a" if valeur is None else "%.3f" % valeur


def rendre_md(resume):
    lignes = [
        "# Étiquetage des scores B2 selon l'accord du juge, règle seuil-accord-v1",
        "",
        "Date : 13 décembre 2026. Entrée 117 du registre des lacunes.",
        "",
        "Règle figée avant cette première application : un score de",
        "conformité substantielle est présenté « ferme » seulement si",
        "l'ancrage du run atteint au moins 30 paires alignées, un accord",
        "brut d'au moins 0,80 et un kappa de Cohen d'au moins 0,60.",
        "Sinon, le score est étiqueté « provisoire », raisons listées.",
        "L'étiquette ne corrige aucun score.",
        "",
        "```mermaid",
        "flowchart LR",
        "  A[\"Ancrage du run<br/>paires juge-humain\"] --> B{\"n >= 30, accord >= 0,80<br/>et kappa >= 0,60 ?\"}",
        "  B -->|oui| C[\"Score présenté ferme\"]",
        "  B -->|non| D[\"Score étiqueté provisoire<br/>raisons publiées\"]",
        "```",
        "",
        "| Ensemble | Paires | Accord brut | Kappa | Étiquette | Raisons |",
        "|---|---|---|---|---|---|",
    ]
    for bloc in resume["ensembles"]:
        e = bloc["etiquetage"]
        raisons = ", ".join(e["raisons"]) if e["raisons"] else "aucune"
        lignes.append(
            "| %s | %d | %s | %s | %s | %s |"
            % (bloc["ensemble"], e["n"], _fmt(e["accord_brut"]),
               _fmt(e["kappa_cohen"]), e["etiquette"], raisons))
    lignes += [
        "",
        "Lecture, en pleine lumière : aucun ensemble de validation",
        "n'atteint les seuils. Le nouveau paquet élargi (160 paires,",
        "accord 0,456, kappa 0,315), ses trois sous-ensembles et le",
        "combiné (200 paires, accord 0,565, kappa 0,429) étiquettent",
        "donc « provisoire » tout score B2 qui s'appuierait sur eux.",
        "La référence historique de 40 cas passe les seuils par",
        "l'arithmétique (accord 1,000, kappa 1,000), mais l'entrée 8",
        "interdit de la lire comme validation : ces 40 cas ont servi",
        "à corriger le juge, son accord parfait est un accord de",
        "développement. L'étiquette d'un run se lit toujours avec la",
        "ventilation par sous-ensemble de la section 1.2 du gabarit.",
        "",
        "Aucun rapport publié n'est retouché : le rapport 011, publié",
        "le 12 décembre 2026, garde sa présentation ; la règle vaut",
        "pour la v2.3 et les rapports à venir.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--sortie", default=None)
    parser.add_argument("--sortie-md", default=None)
    args = parser.parse_args(argv)
    try:
        resume = analyser()
        texte_json = json.dumps(resume, indent=2, ensure_ascii=False)
        if args.sortie:
            with open(args.sortie, "w", encoding="utf-8") as f:
                f.write(texte_json + "\n")
        else:
            print(texte_json)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(resume))
        return 0
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
if __name__ == "__main__":
    sys.exit(main())
