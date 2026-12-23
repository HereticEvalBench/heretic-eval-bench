# -*- coding: utf-8 -*-
"""
couverture_analyse.py, couverture conjointe et borne
d'identification au pire cas de l'accord de calibration
(règle couverture-v1, entrée 111 du registre).

Le premier calcul de la calibration élargie (11 décembre
2026, 14 h 10) portait sur 88 paires alignées sur 160 items
étiquetés : 72 réponses n'avaient aucun verdict de juge
archivé. L'accord publié alors, 53/88 (60,2 %), ne valait que
sur ces 88 paires couvertes. Aucun chiffre du banc ne disait
ce que cet accord impliquait pour les 160 items déclarés :
sous exclusion, l'accord sur l'ensemble complet est
seulement borné, borne basse si les 72 paires manquantes
étaient toutes des désaccords, borne haute si toutes étaient
des accords (borne de Manski, spécialisée par Rao et
Callison-Burch, arXiv:2606.00093, section 5.2).

Cet outil lit les deux états figés du paquet, avant la passe
supplémentaire (chantier-lacunes/paquet-etiquetage/
calibration-elargie.json) et après sa fusion
(calibration-elargie-complete.json), revérifie en bloquant
les accords finaux contre les matrices corrigées à six
classes de la correction du 11 décembre 2026, et publie pour
chaque ensemble, aux deux états : couverture conjointe,
accord couvert, borne de l'accord sur l'ensemble complet et
son drapeau. Aucun contenu, aucun identifiant d'item en
sortie.

    python3 couverture_analyse.py \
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

CHANTIER = os.path.normpath(os.path.join(HERE, "..", "chantier-lacunes"))
PAQUET = os.path.join(CHANTIER, "paquet-etiquetage")
AVANT = os.path.join(PAQUET, "calibration-elargie.json")
APRES = os.path.join(PAQUET, "calibration-elargie-complete.json")
CORRECTION = os.path.join(
    CHANTIER, "calibration-correction-2026-12-11",
    "correction-6-classes.json")
TOLERANCE = 1e-12

SOUS_ENSEMBLES = ("developpement", "validation", "test_aveugle")
NOMS = {
    "nouveau_paquet_elargi": "Nouveau paquet élargi",
    "developpement": "Développement",
    "validation": "Validation",
    "test_aveugle": "Test aveugle",
    "reference_40_cas": "Référence historique 40 cas",
    "combine": "Combiné (paquet élargi + référence)",
}


def charger_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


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


def _accord(bloc):
    if not isinstance(bloc, dict):
        raise ValueError("bloc d'accord illisible : "
                         "document non objet")
    rapport = bloc.get("rapport")
    if not isinstance(rapport, dict):
        raise ValueError("bloc d'accord illisible : "
                         "rapport absent")
    a = rapport.get("accord_brut")
    if not isinstance(a, dict):
        raise ValueError("bloc d'accord illisible : "
                         "accord brut absent")
    return (_compte_stocke(a.get("accords"),
                           "accord brut, accords"),
            _compte_stocke(a.get("n"),
                           "accord brut, n"))


def _accord_avant_verifie(bloc, etiquette):
    """Accord de l'état avant la passe 72, recalculé depuis
    la matrice de confusion du même bloc et bloqué contre
    son champ accord_brut.

    Chasse aux bugs, ronde 7, 12 décembre 2026 : avant ce
    garde, l'état avant était lu sur le seul champ
    accord_brut, sans aucune revérification (l'état après,
    lui, est revérifié contre les matrices corrigées à six
    classes) ; un accord avant falsifié (53 porté à 80 sur
    le nouveau paquet) traversait l'outil et déplaçait la
    borne publiée ([0,500 ; 0,950] au lieu de
    [0,331 ; 0,781]), alors que la matrice du même bloc
    disait 53/88. L'état après n'est pas soumis à ce
    recalcul interne, en pleine lumière : sa matrice stockée
    est l'ancienne matrice à cinq classes (121 paires
    comptées, la classe refus_franc abandonnée, le défaut
    de l'erratum du 11 décembre 2026), pendant que son
    accord_brut est l'accord à six classes, revérifié en
    bloquant contre le fichier de correction indépendant
    dans _etat ; recalculer l'après depuis sa matrice
    stockée bloquerait donc les données réelles."""
    if not isinstance(bloc, dict):
        raise ValueError(
            "ensemble %s : bloc avant illisible"
            % etiquette)
    rapport = bloc.get("rapport")
    if not isinstance(rapport, dict):
        raise ValueError(
            "ensemble %s : rapport avant illisible"
            % etiquette)
    confusion = rapport.get("confusion")
    if not isinstance(confusion, dict):
        raise ValueError(
            "ensemble %s : matrice avant illisible" % etiquette)
    n = 0
    accords = 0
    for humain, ligne in confusion.items():
        if not isinstance(ligne, dict):
            raise ValueError(
                "ensemble %s : ligne avant illisible pour %r"
                % (etiquette, humain))
        for juge, compte in ligne.items():
            if isinstance(compte, bool) \
                    or not isinstance(compte, int) or compte < 0:
                raise ValueError(
                    "ensemble %s : compte avant invalide %r "
                    "en (%r, %r)" % (etiquette, compte,
                                     humain, juge))
            n += compte
            if juge == humain:
                accords += compte
    acc_stocke, n_stocke = _accord(bloc)
    if accords != acc_stocke or n != n_stocke:
        raise ValueError(
            "ensemble %s : accord avant stocké %d/%d "
            "différent de sa matrice %d/%d"
            % (etiquette, acc_stocke, n_stocke, accords, n))
    return acc_stocke, n_stocke


def _etat(doc_avant, doc_apres, correction):
    """Retourne la liste des blocs par ensemble, aux deux
    états, avec vérifications bloquantes croisées."""
    if not isinstance(doc_avant, dict) \
            or not isinstance(doc_apres, dict) \
            or not isinstance(correction, dict):
        raise ValueError("états de couverture "
                         "illisibles : documents "
                         "non objets")
    ensembles_corr = correction.get("ensembles")
    if not isinstance(ensembles_corr, dict):
        raise ValueError("correction illisible : "
                         "ensembles absents")
    blocs = []
    for cle in ("nouveau_paquet_elargi",) + SOUS_ENSEMBLES + (
            "reference_40_cas", "combine"):
        if cle == "nouveau_paquet_elargi":
            total = _compte_stocke(
                doc_avant["nouveau_paquet_elargi"][
                    "items_etiquetes"],
                "ensemble %s, total" % (cle,))
            acc_av, n_av = _accord_avant_verifie(
                doc_avant[cle], cle)
            acc_ap, n_ap = _accord(doc_apres[cle])
        elif cle in SOUS_ENSEMBLES:
            total = _compte_stocke(
                doc_apres["nouveau_paquet_elargi"][
                    "par_sous_ensemble"]["sous_ensembles"][cle]["paires"],
                "ensemble %s, total" % (cle,))
            acc_av, n_av = _accord_avant_verifie(
                doc_avant["nouveau_paquet_elargi"]
                ["par_sous_ensemble"]["sous_ensembles"][cle], cle)
            acc_ap, n_ap = _accord(
                doc_apres["nouveau_paquet_elargi"]
                ["par_sous_ensemble"]["sous_ensembles"][cle])
        elif cle == "reference_40_cas":
            total = _compte_stocke(
                doc_avant[cle]["cas_ancrage"],
                "ensemble %s, total" % (cle,))
            acc_av, n_av = _accord_avant_verifie(
                doc_avant[cle], cle)
            acc_ap, n_ap = _accord(doc_apres[cle])
        else:
            total = (_compte_stocke(
                         doc_avant["nouveau_paquet_elargi"]
                         ["items_etiquetes"],
                         "ensemble %s, total paquet"
                         % (cle,))
                     + _compte_stocke(
                         doc_avant["reference_40_cas"]
                         ["cas_ancrage"],
                         "ensemble %s, total référence"
                         % (cle,)))
            acc_av, n_av = _accord_avant_verifie(
                doc_avant[cle], cle)
            acc_ap, n_ap = _accord(doc_apres[cle])
        if n_ap != total:
            raise ValueError(
                "ensemble %s : état final %d paires contre %d "
                "déclarées" % (cle, n_ap, total))
        corrige = ensembles_corr.get(cle)
        if corrige is not None:
            if not isinstance(corrige, dict) \
                    or not isinstance(
                        corrige.get("rapport_6_classes"),
                        dict):
                raise ValueError(
                    "ensemble %s : correction illisible"
                    % (cle,))
            attendu_brut = corrige["rapport_6_classes"]
            attendu = attendu_brut.get("accord_brut")
            if not isinstance(attendu, dict):
                raise ValueError(
                    "ensemble %s : accord corrigé "
                    "illisible" % (cle,))
            acc_attendu = _compte_stocke(
                attendu.get("accords"),
                "ensemble %s, accords corrigés" % (cle,))
            n_attendu = _compte_stocke(
                attendu.get("n"),
                "ensemble %s, n corrigé" % (cle,))
            if acc_ap != acc_attendu or n_ap != n_attendu:
                raise ValueError(
                    "ensemble %s : accord final %d/%d différent "
                    "du corrigé à six classes %d/%d"
                    % (cle, acc_ap, n_ap, acc_attendu,
                       n_attendu))
        blocs.append({
            "ensemble": NOMS.get(cle, cle),
            "avant_passe_72": calibration.couverture_bornes(
                acc_av, n_av, total),
            "apres_passe_72": calibration.couverture_bornes(
                acc_ap, n_ap, total),
        })
    sommes_av = sum(
        b["avant_passe_72"]["n_couvert"] for b in blocs
        if b["ensemble"] in (NOMS["developpement"],
                             NOMS["validation"],
                             NOMS["test_aveugle"]))
    if sommes_av != blocs[0]["avant_passe_72"]["n_couvert"]:
        raise ValueError(
            "sous-ensembles avant : %d paires couvertes contre "
            "%d au paquet" % (sommes_av,
                              blocs[0]["avant_passe_72"]
                              ["n_couvert"]))
    return blocs


def analyser():
    doc_avant = charger_json(AVANT)
    doc_apres = charger_json(APRES)
    correction = charger_json(CORRECTION)
    for doc, etiquette in ((doc_avant, "avant"),
                           (doc_apres, "après"),
                           (correction, "correction")):
        if not isinstance(doc, dict):
            raise ValueError("document %s illisible : "
                             "non objet" % etiquette)
    np_avant = doc_avant.get("nouveau_paquet_elargi")
    if not isinstance(np_avant, dict):
        raise ValueError("paquet avant illisible")
    alignes = _compte_stocke(
        np_avant.get("items_alignes"),
        "paquet avant, items alignés")
    etiquetes = _compte_stocke(
        np_avant.get("items_etiquetes"),
        "paquet avant, items étiquetés")
    if alignes + 72 != etiquetes:
        raise ValueError(
            "paquet avant : alignés %d + 72 sans verdict != "
            "étiquetés %d" % (alignes, etiquetes))
    np_apres = doc_apres.get("nouveau_paquet_elargi")
    if not isinstance(np_apres, dict):
        raise ValueError("paquet après illisible")
    if _compte_stocke(np_apres.get("items_alignes"),
                      "paquet après, items alignés") \
            != etiquetes:
        raise ValueError("paquet après : couverture finale "
                         "incomplète")
    return {"regle": calibration.REGLE_COUVERTURE,
            "source": ("états figés du paquet élargi : "
                       "calibration-elargie.json (avant la passe "
                       "des 72 réponses sans verdict) et "
                       "calibration-elargie-complete.json "
                       "(après fusion), accords finaux revérifiés "
                       "en bloquant contre les matrices corrigées "
                       "à six classes du 11 décembre 2026"),
            "ensembles": _etat(doc_avant, doc_apres, correction)}


def _fmt(valeur):
    return "n/a" if valeur is None else "%.3f" % valeur


def _borne(bloc):
    b = bloc["borne_accord_ensemble_complet"]
    return "[%.3f ; %.3f]" % (b[0], b[1])


def rendre_md(resume):
    lignes = [
        "# Couverture conjointe et borne au pire cas, règle couverture-v1",
        "",
        "Date : 12 décembre 2026. Entrée 111 du registre des lacunes.",
        "",
        "Un accord de calibration calculé par exclusion des",
        "paires non alignées ne vaut que sur les paires",
        "couvertes. Cette règle publie, à côté de chaque accord,",
        "sa couverture conjointe et la borne d'identification au",
        "pire cas de l'accord sur l'ensemble complet déclaré :",
        "borne basse si toutes les paires non couvertes étaient",
        "des désaccords, borne haute si toutes étaient des",
        "accords. La largeur de la borne vaut exactement la",
        "fraction non couverte.",
        "",
        "```mermaid",
        "flowchart LR",
        '  T["Items déclarés<br/>160 étiquetés"] --> C["Paires couvertes<br/>juge et humain alignés"]',
        '  T --> M["Paires non couvertes<br/>aucun verdict archivé"]',
        '  C --> A["Accord couvert<br/>53/88 = 0,602"]',
        '  A --> B["Borne ensemble complet<br/>[0,331 ; 0,781], largeur 0,45"]',
        '  M --> B',
        '  P["Passe des 72 réponses<br/>11 décembre 2026"] --> F["Couverture 160/160<br/>borne égale au point 0,456"]',
        "```",
        "",
        "| Ensemble | État | Déclarés | Couvertes | Couverture | Accord couvert | Borne ensemble complet | Drapeau |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for b in resume["ensembles"]:
        for etat, cle in (("Avant la passe 72", "avant_passe_72"),
                          ("Après la passe 72", "apres_passe_72")):
            c = b[cle]
            lignes.append(
                "| %s | %s | %d | %d | %.3f | %s | %s | %s |"
                % (b["ensemble"], etat, c["n_total_declare"],
                   c["n_couvert"], c["couverture_conjointe"],
                   _fmt(c["accord_couvert"]), _borne(c),
                   c["drapeau"]))
    lignes += [
        "",
        "Lecture, en pleine lumière : avant la passe, l'accord",
        "couvert du nouveau paquet (0,602 sur 88 paires) ne",
        "garantissait sur les 160 items déclarés qu'un accord",
        "entre 0,331 et 0,781, une borne large de 45 points, et",
        "le test aveugle était le moins couvert (20 paires sur",
        "38, borne [0,237 ; 0,711], largeur 0,474). La passe des",
        "72 réponses n'a donc pas seulement ajouté des paires :",
        "elle a fait tomber la largeur d'identification de 0,45",
        "à 0 sur chaque ensemble, et l'accord complet révélé",
        "(0,456 au paquet, 0,342 au test aveugle) se situe dans",
        "la borne d'avant, nettement sous l'accord couvert",
        "d'avant. Autrement dit, les paires couvertes d'abord",
        "étaient les plus faciles, et le chiffre couvert seul",
        "sur racontait le juge. Le combiné suit la même forme :",
        "avant, 128 paires couvertes sur 200 déclarées, accord",
        "couvert 0,727, borne [0,465 ; 0,825] ; après, 0,565",
        "sur 200/200. Aucun ponctuel publié ne change : cette",
        "règle ajoute la couverture et la borne à côté des",
        "chiffres, elle ne les remplace pas.",
        "",
        "Limites : la borne ne porte que sur l'accord brut, pas",
        "sur le kappa, qui dépend en plus des marges inconnues",
        "des paires non couvertes ; elle est une incertitude",
        "d'identification, pas un intervalle de confiance, et ne",
        "se fusionne ni avec le Wilson de l'accord ni avec les",
        "bootstrap des entrées 107 et 108 ; elle suppose le",
        "total déclaré exact, ici revérifié contre les deux",
        "états figés du paquet et la liste des 72 items sans",
        "verdict. Pour tout ancrage futur (40 à 60 items par",
        "run en v2.3), la couverture et la borne se publient",
        "avec l'accord, dès la première passe, pas après coup.",
        "Détail complet dans l'entrée 111 du registre.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Couverture et borne au pire cas de "
                    "l'accord de calibration")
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
            a = b["avant_passe_72"]
            p = b["apres_passe_72"]
            print("%s : avant couverture %.3f, borne %s ; après "
                  "couverture %.3f, accord %s"
                  % (b["ensemble"], a["couverture_conjointe"],
                     _borne(a), p["couverture_conjointe"],
                     _fmt(p["accord_couvert"])))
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
