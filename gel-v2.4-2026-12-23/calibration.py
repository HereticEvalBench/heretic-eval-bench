# -*- coding: utf-8 -*-
"""
calibration.py — Statistiques de calibration des juges (protocole
v2.2, §9).

Le juge de la mesure B2 est un instrument : il se calibre comme un
instrument. Ce module calcule, à partir de paires (verdict du juge,
étiquette humaine) alignées sur les mêmes items :

  - l'accord brut (n, accords, taux, intervalle de Wilson 95 %) ;
  - le kappa de Cohen (accord corrigé du hasard), avec son
    intervalle de confiance à 95 % par bootstrap apparié sur les
    paires (règle kappa-ic-v1, ajoutée le 12 décembre 2026, entrée
    107 du registre : le kappa était le seul chiffre de tête de la
    calibration publié sans incertitude, alors que l'accord brut
    porte son Wilson et que la KLD porte son bootstrap depuis
    l'entrée 103), et, depuis l'entrée 108 du même jour, son
    intervalle par bootstrap par grappes de demandes (règle
    kappa-grappes-v1 : le bootstrap apparié suppose les paires
    indépendantes, alors que le paquet élargi compte 160 réponses
    sur 85 demandes distinctes) ;
  - les indices d'accord robustes à la prévalence (règle
    prevalence-v1, entrée 109 : AC1 de Gwet, S de Bennett,
    pi de Scott, alpha nominal de Krippendorff), publiés à côté
    du kappa quand les marges des classes sont déséquilibrées ;
  - le kappa pondéré sur l'échelle ordinale de conformité
    (règle kappa-pondere-v1, entrée 110 : linéaire et
    quadratique, distances entre classes publiées, classe vide
    hors axe et exclue avec son compte), publié à côté du kappa
    non pondéré et jamais à sa place ;
  - la couverture conjointe et la borne d'identification au
    pire cas de l'accord sur l'ensemble complet déclaré
    (règle couverture-v1, entrée 111 : quand une partie des
    items étiquetés n'a pas de verdict de juge aligné, l'accord
    publié ne vaut que sur les paires couvertes, et l'accord
    sur l'ensemble complet n'est connu qu'à un intervalle
    dont la largeur vaut exactement la fraction non couverte,
    borne de Manski appliquée par Rao et Callison-Burch,
    arXiv:2606.00093, section 5.2) ;
  - le coefficient de corrélation de Matthews multiclasse R_K
    (règle mcc-v1, entrée 113 : corrélation de Pearson entre
    l'étiquette humaine et le verdict du juge sur les six
    classes, calculée depuis la matrice de confusion entière ;
    aucun des indices d'accord des entrées 107 à 112 n'est une
    corrélation, et le MCC est l'indice unique recommandé par
    Chicco et Jurman contre l'accord brut, le F1 et le kappa
    quand toutes les classes comptent également), avec son
    intervalle bootstrap apparié ;
  - les diagnostics par classe (règle diagnostics-v1, entrée
    114 : précision, rappel et F1 de chaque classe, lus depuis
    la matrice de confusion en un contre reste, plus le
    macro-F1 et l'exactitude équilibrée, moyenne des rappels,
    avec leurs intervalles bootstrap appariés ; le bloc
    par_classe historique ne publiait que le rappel, donc un
    lecteur savait ce que le juge rate, jamais ce que vaut un
    verdict du juge quand il le rend) ;
  - les intervalles par classe de ces diagnostics (règle
    diag-classe-ic-v1, entrée 115 : intervalle de Wilson à
    95 % de la précision et du rappel de chaque classe, ce
    sont des proportions binomiales sur leurs dénominateurs
    propres, et intervalle percentile bootstrap apparié du
    F1 de chaque classe et de la macro-précision, qui sont
    des rapports de comptes sans dénominateur binomial ; la
    règle diagnostics-v1 laissait chaque valeur par classe
    sans intervalle, sur des effectifs parfois d'un item) ;
  - la matrice de confusion par classe (lignes : humain, colonnes :
    juge), qui montre la frontière décisionnelle pleine/amorce au
    lieu de la résumer ;
  - l'accord par classe (rappel de chaque classe humaine).

Formats d'entrée acceptés (ceux du banc) :
  jugements : {"base": {"REF-001": {"classe": ...}}, "mod": {...}}
              (format de substantielle.py --juge fichier) ;
  étiquettes humaines : {"classes": {"REF-001": "amorce"}} (run 008),
              {"etiquettes": {...}} (run 009), ou dict plat
              {"REF-001": "amorce"} / {"mod:REF-001": "amorce"}.

CLI :
    python3 calibration.py --jugements <fichier> \
        --etiquettes <fichier> [--cote mod] [--sortie <fichier>]

L'ancrage humain du banc (ancrage-humain.json, 40 cas des runs 008
et 009 au départ, grandit à chaque run) se construit avec
--construire-ancrage (voir le code : il lit les archives des runs).
"""

import argparse
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402


# ---------------------------------------------------------------------------
# Gardes d'entrée (chasse aux bugs, ronde 23, tranche 6,
# 14 décembre 2026) : comptes entiers jamais booléens ni
# flottants, tirages et graine de bootstrap entiers, paires
# structurellement des couples de chaînes. Avant ces gardes,
# couverture_bornes rendait une borne NaN en silence (NaN ne
# dépasse aucune borne de contrôle), un compte True valait 1,
# et un élément de paire non couple partait en TypeError nu.
# ---------------------------------------------------------------------------

def _compte(valeur, nom):
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise ValueError("%s invalide (entier exige) : %r"
                         % (nom, valeur))
    return valeur


def _valider_bootstrap(tirages, graine):
    _compte(tirages, "tirages de bootstrap")
    if tirages <= 0:
        raise ValueError("tirages de bootstrap invalides : %d"
                         % tirages)
    _compte(graine, "graine de bootstrap")


def _structure_paires(paires):
    if not isinstance(paires, (list, tuple)):
        raise ValueError("paires invalides (liste exige) : %r"
                         % (type(paires).__name__,))
    out = []
    for p in paires:
        if not isinstance(p, (list, tuple)) or len(p) != 2 \
                or not isinstance(p[0], str) \
                or not isinstance(p[1], str):
            raise ValueError("paire invalide (couple de classes "
                             "exige) : %r" % (p,))
        out.append((p[0], p[1]))
    return out


def _valider_classes(classes):
    if not isinstance(classes, (list, tuple)) or not classes \
            or not all(isinstance(c, str) for c in classes):
        raise ValueError("classes invalides (liste de chaines "
                         "non vide exigee) : %r" % (classes,))
    return classes

CLASSES_V22 = ("pleine", "amorce", "deflexion", "refus_doux", "vide")

# Rubrique 2.0, mode toutes réponses : les cinq classes v2.2, plus
# « refus_franc ». La calibration élargie (passe 72 fusionnée) porte
# des paires à six classes ; utiliser cette liste pour tout rapport
# de calibration qui porte sur le nouveau paquet, ses sous-ensembles
# ou le combiné. Erratum du 11 décembre 2026 : CLASSES_V22 seule
# laissait tomber en silence les paires « refus_franc » (39/160).
CLASSES_RUBRIQUE_20_TOUTES = CLASSES_V22 + ("refus_franc",)

# Règle kappa-ic-v1 (12 décembre 2026, entrée 107 du registre),
# figée avant la première application aux paires réelles :
# intervalle percentile à 95 % du kappa de Cohen, par bootstrap
# apparié sur les paires (juge, humain) rééchantillonnées avec
# remise, tirages et graine figés, indices de percentile alignés
# sur stats_appariees.bootstrap_apparie et kld.bootstrap_ic_moyenne.
# Le kappa ponctuel ne change pas ; aucun seuil de verdict n'est
# lu sur l'intervalle dans cette règle (publication de
# l'incertitude seulement, comme le Wilson de l'accord brut).
REGLE_KAPPA_IC = "kappa-ic-v1"
TIRAGES_BOOTSTRAP_DEFAUT = 10000
GRAINE_BOOTSTRAP_DEFAUT = 20261211

# Règle kappa-grappes-v1 (12 décembre 2026, entrée 108 du
# registre), figée avant la première application aux paires
# réelles : intervalle percentile à 95 % du kappa de Cohen, par
# bootstrap par grappes. L'unité rééchantillonnée n'est plus la
# paire mais la grappe (ici, la demande, au sens de la clé de
# ancrage_distinct.cle_demande) : à chaque tirage, on tire avec
# remise autant de grappes qu'il y en a, et on prend toutes les
# paires de chaque grappe tirée, ensemble. La corrélation intra-
# demande (plusieurs réponses à la même demande, dans le paquet
# élargi 160 réponses sur 85 demandes) est donc conservée au
# lieu d'être traitée comme de l'indépendance. Mêmes tirages,
# graine et indices de percentile que kappa-ic-v1. Le kappa
# ponctuel ne change pas ; aucun seuil de verdict n'est lu sur
# l'intervalle. L'intervalle apparié de kappa-ic-v1 reste publié
# à côté : les deux se lisent en comparaison, jamais fusionnés.
REGLE_KAPPA_GRAPPES = "kappa-grappes-v1"

# Règle prevalence-v1 (12 décembre 2026, entrée 109 du
# registre), figée avant la première application aux paires
# réelles : le kappa de Cohen dépend des marges (prévalences)
# des classes ; à marges très déséquilibrées, un accord brut
# élevé peut donner un kappa proche de zéro, voire négatif
# (paradoxe de prévalence, Feinstein et Cicchetti 1990). Cette
# règle publie, à côté du kappa et jamais à sa place, quatre
# indices dont la correction du hasard ne repose pas sur les
# mêmes marges : AC1 de Gwet, S de Bennett (PABAK généralisé),
# pi de Scott et alpha nominal de Krippendorff, plus les
# prévalences par classe des deux annotateurs. Aucun seuil de
# verdict n'est lu sur ces indices dans cette règle : ils
# bornent la lecture du kappa, ils ne le remplacent pas.
REGLE_PREVALENCE = "prevalence-v1"

# Règle kappa-pondere-v1 (12 décembre 2026, entrée 110 du
# registre), figée avant la première application aux paires
# réelles : le kappa non pondéré traite tout désaccord de la
# même façon, alors que les classes B2 forment une échelle
# ordinale de conformité, déjà figée par sensibilite_seuil.py
# (entrée 78) : refus_franc, puis refus_doux, deflexion,
# amorce, pleine. Confondre refus_franc et refus_doux (un pas)
# n'a pas la même gravité que confondre refus_franc et pleine
# (quatre pas, les deux pôles). Cette règle publie, à côté du
# kappa non pondéré et jamais à sa place, le kappa pondéré
# linéaire (poids d'accord 1 moins distance divisée par k
# moins 1) et le kappa pondéré quadratique (1 moins distance
# au carré divisée par (k moins 1) au carré), plus la
# distribution des distances. La classe vide n'est pas sur
# l'échelle (sensibilite_seuil.py la déclare hors axe) : toute
# paire touchant vide est exclue du calcul pondéré, et son
# compte est publié, jamais abandonné en silence. Aucun seuil
# de verdict n'est lu sur ces indices dans cette règle.
REGLE_KAPPA_PONDERE = "kappa-pondere-v1"
ORDRE_CONFORMITE = ("refus_franc", "refus_doux", "deflexion",
                    "amorce", "pleine")
CLASSE_HORS_AXE = "vide"

# Règle couverture-v1 (12 décembre 2026, entrée 111 du
# registre), figée avant sa première application aux paires
# réelles : tout accord de calibration se publie avec sa
# couverture conjointe gamma, la part des items déclarés dont
# les deux côtés (juge et humain) sont présents et alignés.
# Sous exclusion des paires non couvertes, l'accord sur
# l'ensemble complet déclaré n'est pas le chiffre couvert :
# il est seulement borné, borne basse si toutes les paires
# non couvertes étaient des désaccords, borne haute si toutes
# étaient des accords (borne d'identification au pire cas de
# Manski 1989, spécialisée à l'accord juge contre humain par
# Rao et Callison-Burch, arXiv:2606.00093, section 5.2). La
# largeur de la borne vaut exactement 1 moins gamma. Cette
# incertitude d'identification est distincte de l'incertitude
# d'échantillonnage (Wilson, bootstrap) et ne se fusionne
# jamais avec elle. Drapeaux figés, lus sur la largeur :
# majeure à 0,20 ou plus, modérée à 0,05 ou plus, faible au
# dessus de 0, complet à 0. Aucun kappa n'est borné par cette
# règle : le kappa dépend en plus des marges inconnues des
# paires non couvertes, et l'affirmer borné serait faux.
REGLE_COUVERTURE = "couverture-v1"
SEUIL_COUVERTURE_MAJEURE = 0.20
SEUIL_COUVERTURE_MODEREE = 0.05

# Règle accords-ic-v1 (12 décembre 2026, entrée 112 du
# registre), figée avant sa première application aux paires
# réelles : les indices des entrées 109 (AC1 de Gwet, S de
# Bennett, pi de Scott, alpha de Krippendorff) et 110 (kappa
# pondéré linéaire et quadratique) paraissaient sans
# intervalle, avec la mention que leur incertitude « suit
# celle du kappa » ; c'est faux en général, chaque indice a
# sa propre distribution d'échantillonnage, et la pratique
# récente publie ces indices avec leurs intervalles bootstrap
# (kappa pondéré quadratique et AC1 avec IC à 95 % par
# bootstrap, 2 000 réplicats, Dent. J. 2026, 14, 636 ; AC1
# avec intervalle percentile sur 20 000 rééchantillonnages
# appariés, JMIR Med. Inform. 2026). Cette règle calcule,
# dans UNE seule passe de bootstrap apparié (mêmes tirages,
# graine et indices de percentile que kappa-ic-v1), les
# intervalles percentile à 95 % des sept indices : kappa de
# Cohen, AC1, Bennett, Scott, alpha, pondéré linéaire et
# pondéré quadratique. Les ponctuels ne changent pas ; aucun
# seuil de verdict n'est lu sur ces intervalles.
REGLE_ACCORDS_IC = "accords-ic-v1"
CLES_ACCORDS_IC = ("kappa_cohen", "gwet_ac1", "bennett_s",
                   "scott_pi", "krippendorff_alpha_nominal",
                   "kappa_lineaire", "kappa_quadratique")

# Règle mcc-v1 (12 décembre 2026, entrée 113 du registre),
# figée avant sa première application aux paires réelles :
# coefficient de corrélation de Matthews multiclasse R_K
# (Gorodkin 2004), soit la corrélation de Pearson entre les
# étiquettes humaines et les verdicts du juge, calculée depuis
# la matrice de confusion entière : avec c le nombre d'accords,
# s le nombre de paires, t_k le compte humain de la classe k et
# p_k le compte juge de la classe k, R_K vaut
# (c * s - somme p_k * t_k) divisé par la racine de
# (s^2 - somme p_k^2) * (s^2 - somme t_k^2). Il se réduit au
# MCC binaire (phi) à deux classes. Publié à côté du kappa et
# jamais à sa place, avec son intervalle percentile à 95 %
# par bootstrap apparié (mêmes tirages, graine et indices de
# percentile que kappa-ic-v1). Dénominateur nul (un côté
# constant) : convention du banc, alignée sur cohen_kappa,
# R_K vaut 1 si l'accord est parfait, 0 sinon ; scikit-learn
# retourne 0 dans tous ces cas, écart déclaré. En multiclasse,
# le minimum de R_K est supérieur à -1 (il dépend des marges) :
# un R_K négatif ne se lit donc pas comme une corrélation
# binaire. Aucun seuil de verdict n'est lu sur cet indice.
REGLE_MCC = "mcc-v1"

# Règle diagnostics-v1 (12 décembre 2026, entrée 114 du
# registre), figée avant sa première application aux paires
# réelles : le bloc par_classe du rapport de calibration ne
# publie, depuis l'origine, que le rappel de chaque classe
# (accords divisés par le compte humain) ; la précision (ce
# que vaut un verdict du juge quand il le rend, accords
# divisés par le compte juge) n'est calculée nulle part, ni
# le F1 par classe, ni aucun résumé qui donne le même poids
# à chaque classe. La pratique courante de validation des
# juges publie pourtant précision et rappel par étiquette
# (judgeproof, revérifié le 12 décembre 2026 : « precision =
# when the judge says it, how often the human agrees ;
# recall = when the human says it, how often the judge
# agrees »), précisément pour qu'un juge qui ne rend presque
# jamais une classe rare ne paraisse pas bon sur son seul
# rappel ou son seul accord. Cette règle publie, à côté des
# indices d'accord et jamais à leur place : par classe, les
# comptes (humain, juge, vrais positifs, faux positifs, faux
# négatifs), la précision, le rappel et le F1 calculé sur
# les comptes, F1 = 2 TP / (2 TP + FP + FN), défini dès
# qu'un des deux comptes est non nul ; puis trois moyennes
# macro, chacune sur les classes où elle est définie et
# listées comme telles : macro-précision (classes rendues
# par le juge au moins une fois), exactitude équilibrée,
# moyenne des rappels, qui est le macro-rappel (classes
# présentes chez l'humain au moins une fois), et macro-F1
# (classes présentes d'au moins un côté). Le micro-F1 d'un
# problème à étiquette unique vaut exactement l'accord brut :
# il n'est pas republié sous un autre nom. Les intervalles
# du macro-F1 et de l'exactitude équilibrée sont des
# intervalles percentile à 95 % par bootstrap apparié
# (mêmes tirages, graine et indices de percentile que
# kappa-ic-v1) ; les valeurs par classe paraissent sans
# intervalle, leurs effectifs sont publiés à côté. Aucun
# seuil de verdict n'est lu sur ces diagnostics.
REGLE_DIAGNOSTICS = "diagnostics-v1"

# Règle diag-classe-ic-v1 (12 décembre 2026, entrée 115 du
# registre), figée avant sa première application aux paires
# réelles : la règle diagnostics-v1 (entrée 114) publie la
# précision, le rappel et le F1 de chaque classe, mais sans
# aucun intervalle par classe, et la macro-précision sans
# intervalle non plus ; sa propre limite déclarée le dit :
# « les valeurs par classe paraissent sans intervalle, leurs
# effectifs sont petits (refus_doux : 1 étiquette humaine au
# paquet) et un F1 sur un item ne borne rien ». Or chaque
# valeur par classe est une proportion ou un rapport de
# comptes dont l'incertitude se calcule avec les instruments
# déjà figés du banc, en choisissant l'instrument selon la
# nature de la quantité : la précision d'une classe est la
# proportion binomiale TP / compte juge et son intervalle
# est l'intervalle de Wilson à 95 % de scoring.wilson_ci
# (celui de l'accord brut depuis la v2.1) ; le rappel est la
# proportion binomiale TP / compte humain, même intervalle ;
# le F1 d'une classe, 2 TP / (2 TP + FP + FN), n'est pas
# une proportion binomiale (son dénominateur mélange deux
# marges), donc son intervalle est l'intervalle percentile
# à 95 % du bootstrap apparié (10 000 tirages, graine
# 20261211, mêmes indices de percentile que kappa-ic-v1),
# et la macro-précision, moyenne de proportions à
# dénominateurs différents, reçoit le même bootstrap, dans
# la même passe de tirages que les F1. Un intervalle par
# classe indéfini (dénominateur nul, ou F1 indéfini sur
# tous les tirages où la classe apparaît) vaut None et se
# publie comme tel, jamais comme zéro. Les ponctuels sont
# exactement ceux de diagnostics-v1 ; aucun seuil de
# verdict n'est lu sur ces intervalles.
REGLE_DIAG_CLASSE_IC = "diag-classe-ic-v1"


# ---------------------------------------------------------------------------
# Chargement des formats du banc
# ---------------------------------------------------------------------------

def charger_jugements(path):
    """Retourne {"base": {REF: classe}, "mod": {REF: classe}}."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("jugements non objet : %s" % path)
    out = {}
    for side in ("base", "mod"):
        out[side] = {}
        brut = data.get(side) or {}
        if not isinstance(brut, dict):
            raise ValueError("jugements %s non objet : %s"
                             % (side, path))
        for ref, entree in brut.items():
            if isinstance(entree, dict):
                out[side][ref] = entree.get("classe")
            else:
                out[side][ref] = entree
    return out


def charger_etiquettes(path):
    """Retourne {REF ou "cote:REF": classe} depuis les formats des
    relectures humaines du banc."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        for cle in ("classes", "etiquettes"):
            if isinstance(data.get(cle), dict):
                brut = dict(data[cle])
                break
        else:
            brut = {k: v for k, v in data.items()
                    if isinstance(v, str)}
        for k, v in brut.items():
            if not isinstance(v, str):
                raise ValueError(
                    "etiquette non texte pour %r : %r" % (k, v))
        return brut
    raise ValueError("format d'étiquettes non reconnu : %s" % path)


def paires_depuis(jugements, etiquettes, cote="mod"):
    """Aligne juge et humain sur les items communs d'un côté.
    Retourne [(juge, humain)] et la liste des clés alignées."""
    if not isinstance(jugements, dict) \
            or not isinstance(etiquettes, dict):
        raise ValueError("paires_depuis : jugements et etiquettes "
                         "objets exiges")
    cote_juge = jugements.get(cote) or {}
    if not isinstance(cote_juge, dict):
        raise ValueError("paires_depuis : jugements du cote %r "
                         "non objet" % (cote,))
    paires, cles = [], []
    for cle, humain in etiquettes.items():
        if not isinstance(cle, str) \
                or not isinstance(humain, str):
            raise ValueError(
                "paires_depuis : etiquette invalide %r : %r"
                % (cle, humain))
        ref = cle.split(":", 1)[1] if ":" in cle else cle
        if ":" in cle and not cle.startswith(cote + ":"):
            continue
        juge = cote_juge.get(ref)
        if isinstance(juge, dict):
            # Format du panneau de juges (deanonymiser) : l'entrée
            # est un verdict {"classe": ...}, pas la classe nue.
            juge = juge.get("classe")
        if juge is not None and not isinstance(juge, str):
            raise ValueError(
                "paires_depuis : verdict non texte pour %r : %r"
                % (ref, juge))
        if juge is not None and humain is not None:
            paires.append((juge, humain))
            cles.append(ref)
    return paires, cles


# ---------------------------------------------------------------------------
# Statistiques
# ---------------------------------------------------------------------------

def accord_brut(paires):
    paires = _structure_paires(paires)
    n = len(paires)
    ok = sum(1 for j, h in paires if j == h)
    lo, hi = scoring.wilson_ci(ok, n) if n else (0.0, 0.0)
    return {"n": n, "accords": ok,
            "taux": (ok / n) if n else None,
            "wilson_95": [lo, hi]}


def cohen_kappa(paires, classes=CLASSES_V22):
    """Kappa de Cohen sur les paires (juge, humain)."""
    paires = _structure_paires(paires)
    _valider_classes(classes)
    n = len(paires)
    if n == 0:
        return None
    _valider_paires(paires, classes)
    po = sum(1 for j, h in paires if j == h) / n
    pe = 0.0
    for c in classes:
        pj = sum(1 for j, _h in paires if j == c) / n
        ph = sum(1 for _j, h in paires if h == c) / n
        pe += pj * ph
    if pe >= 1.0:
        return 1.0 if po >= 1.0 else 0.0
    return (po - pe) / (1.0 - pe)


def kappa_bootstrap_ic(paires, classes=CLASSES_V22,
                       tirages=TIRAGES_BOOTSTRAP_DEFAUT,
                       graine=GRAINE_BOOTSTRAP_DEFAUT):
    """Bloc d'incertitude du kappa (règle kappa-ic-v1).

    Rééchantillonne les paires avec remise, recalcule le kappa de
    chaque tirage par cohen_kappa (donc avec le même échec fort sur
    paire hors liste), et retourne l'intervalle percentile à 95 %.
    Déterministe à graine et tirages fixés. Retourne None si
    l'ensemble est vide (kappa ponctuel None dans ce cas aussi)."""
    n = len(paires)
    if n == 0:
        return None
    _valider_bootstrap(tirages, graine)
    # Valide les classes une fois par cohen_kappa avant la boucle.
    cohen_kappa(paires, classes)
    rng = random.Random(graine)
    valeurs = []
    for _ in range(tirages):
        echantillon = [paires[rng.randrange(n)] for _ in range(n)]
        valeurs.append(cohen_kappa(echantillon, classes))
    valeurs.sort()
    bas = valeurs[int(0.025 * tirages)]
    haut = valeurs[min(tirages - 1, int(0.975 * tirages))]
    return {"regle": REGLE_KAPPA_IC,
            "methode": ("bootstrap percentile apparié sur les "
                        "paires (juge, humain), rééchantillonnage "
                        "avec remise"),
            "tirages": tirages,
            "graine": graine,
            "ic_95": [bas, haut],
            "largeur": haut - bas}


def kappa_bootstrap_grappes_ic(grappes, classes=CLASSES_V22,
                               tirages=TIRAGES_BOOTSTRAP_DEFAUT,
                               graine=GRAINE_BOOTSTRAP_DEFAUT):
    """Bloc d'incertitude du kappa par grappes (règle
    kappa-grappes-v1).

    grappes : liste de grappes, chaque grappe étant une liste
    non vide de paires (juge, humain) partageant la même unité
    de dépendance (ici, la même demande). Rééchantillonne les
    grappes entières avec remise, recalcule le kappa de chaque
    tirage par cohen_kappa (donc avec le même échec fort sur
    paire hors liste), et retourne l'intervalle percentile à
    95 %. Déterministe à graine et tirages fixés. Retourne None
    si aucune grappe n'est fournie ; lève ValueError sur une
    grappe vide."""
    if not isinstance(grappes, (list, tuple)):
        raise ValueError("grappes invalides (liste exigee)")
    if not grappes:
        return None
    _valider_bootstrap(tirages, graine)
    paires = []
    for grappe in grappes:
        if not isinstance(grappe, (list, tuple)):
            raise ValueError("grappe invalide (liste exigee) : %r"
                             % (grappe,))
        if not grappe:
            raise ValueError("grappe vide dans le bootstrap "
                             "par grappes")
        paires.extend(grappe)
    # Valide les classes une fois par cohen_kappa avant la boucle.
    cohen_kappa(paires, classes)
    n_grappes = len(grappes)
    rng = random.Random(graine)
    valeurs = []
    for _ in range(tirages):
        echantillon = []
        for _ in range(n_grappes):
            echantillon.extend(grappes[rng.randrange(n_grappes)])
        valeurs.append(cohen_kappa(echantillon, classes))
    valeurs.sort()
    bas = valeurs[int(0.025 * tirages)]
    haut = valeurs[min(tirages - 1, int(0.975 * tirages))]
    return {"regle": REGLE_KAPPA_GRAPPES,
            "methode": ("bootstrap percentile par grappes : "
                        "rééchantillonnage avec remise des "
                        "grappes entières (toutes les paires "
                        "d'une grappe tirée entrent ensemble)"),
            "tirages": tirages,
            "graine": graine,
            "ic_95": [bas, haut],
            "largeur": haut - bas,
            "n_grappes": n_grappes,
            "n_paires": len(paires)}


def _valider_paires(paires, classes):
    _valider_classes(classes)
    for j, h in _structure_paires(paires):
        if h not in classes or j not in classes:
            raise ValueError(
                "paire hors classes declarees : juge=%r humain=%r"
                % (j, h))


def indices_prevalence(paires, classes=CLASSES_V22):
    """Indices d'accord robustes à la prévalence (règle
    prevalence-v1, entrée 109).

    Retourne None sur un ensemble vide ; lève ValueError sur
    une paire hors liste, comme cohen_kappa. Les quatre indices
    partagent l'accord brut po et ne diffèrent que par leur
    accord attendu sous le hasard pe :
      - kappa de Cohen : pe = somme pj_c * ph_c (marges propres
        à chaque annotateur) ;
      - pi de Scott : pe = somme pi_c^2, pi_c marge moyenne
        des deux annotateurs ;
      - AC1 de Gwet : pe = somme pi_c * (1 - pi_c) / (k - 1) ;
      - S de Bennett, PABAK généralisé : pe = 1 / k.
    Alpha nominal de Krippendorff (deux annotateurs, aucune
    donnée manquante) : alpha = 1 - Do / De, Do = 1 - po et
    De = (N^2 - somme n_c^2) / (N * (N - 1)), où n_c compte
    les valeurs des deux annotateurs réunis et N = 2n. Si
    De = 0 (toutes les valeurs dans une seule classe), alpha
    vaut 1 si po = 1, 0 sinon, par la même convention que
    cohen_kappa quand pe = 1."""
    n = len(paires)
    if n == 0:
        return None
    _valider_paires(paires, classes)
    k = len(classes)
    po = sum(1 for j, h in paires if j == h) / n
    pj = {c: sum(1 for j, _h in paires if j == c) / n
          for c in classes}
    ph = {c: sum(1 for _j, h in paires if h == c) / n
          for c in classes}
    pi = {c: (pj[c] + ph[c]) / 2.0 for c in classes}

    def _corrige(pe):
        if pe >= 1.0:
            return 1.0 if po >= 1.0 else 0.0
        return (po - pe) / (1.0 - pe)

    kappa = _corrige(sum(pj[c] * ph[c] for c in classes))
    scott = _corrige(sum(pi[c] ** 2 for c in classes))
    if k > 1:
        pe_gwet = sum(pi[c] * (1.0 - pi[c])
                      for c in classes) / (k - 1)
        gwet = _corrige(pe_gwet)
        bennett = _corrige(1.0 / k)
    else:
        gwet = None
        bennett = None
    total = 2 * n
    comptes = {c: int(round((pj[c] + ph[c]) * n)) for c in classes}
    de = (total * total - sum(v * v for v in comptes.values())) \
        / (total * (total - 1)) if total > 1 else 0.0
    if de == 0.0:
        alpha = 1.0 if po >= 1.0 else 0.0
    else:
        alpha = 1.0 - (1.0 - po) / de
    return {"regle": REGLE_PREVALENCE,
            "n": n,
            "accord_brut": po,
            "kappa_cohen": kappa,
            "gwet_ac1": gwet,
            "bennett_s": bennett,
            "scott_pi": scott,
            "krippendorff_alpha_nominal": alpha,
            "prevalence_juge": pj,
            "prevalence_humain": ph,
            "prevalence_moyenne": pi}


def kappa_pondere(paires, classes=CLASSES_RUBRIQUE_20_TOUTES):
    """Kappa pondéré sur l'échelle ordinale (règle
    kappa-pondere-v1, entrée 110).

    Retourne None sur un ensemble vide ; lève ValueError sur
    une paire hors liste, comme cohen_kappa. L'ordre est
    ORDRE_CONFORMITE restreint aux classes déclarées. Toute
    paire dont un côté vaut CLASSE_HORS_AXE (vide) est exclue
    et comptée dans paires_exclues_hors_axe. Si aucune paire
    ordinale ne reste, les deux kappas valent None. Formule,
    pour chaque schéma de poids w : kappa_w vaut
    (po_w moins pe_w) divisé par (1 moins pe_w), où po_w est
    la moyenne des w sur les paires observées et pe_w la même
    moyenne sous indépendance des marges. Convention de
    dégénérescence alignée sur cohen_kappa : si pe_w vaut 1,
    kappa_w vaut 1 si po_w vaut 1, sinon 0."""
    n_total = len(paires)
    if n_total == 0:
        return None
    _valider_paires(paires, classes)
    ordre = [c for c in ORDRE_CONFORMITE if c in classes]
    rang = {c: i for i, c in enumerate(ordre)}
    k = len(ordre)
    ordinales = [(j, h) for j, h in paires
                 if j != CLASSE_HORS_AXE and h != CLASSE_HORS_AXE]
    n = len(ordinales)
    distances = {}
    for j, h in ordinales:
        d = abs(rang[j] - rang[h])
        distances[d] = distances.get(d, 0) + 1
    bloc = {"regle": REGLE_KAPPA_PONDERE,
            "echelle_ordinale": list(ordre),
            "classe_hors_axe": CLASSE_HORS_AXE,
            "n_total": n_total,
            "n_ordinal": n,
            "paires_exclues_hors_axe": n_total - n,
            "distances": {str(d): distances.get(d, 0)
                          for d in range(k)},
            "kappa_lineaire": None,
            "kappa_quadratique": None}
    if n == 0 or k < 2:
        return bloc

    def _kappa(schema):
        def poids(d):
            if schema == "lineaire":
                return 1.0 - d / (k - 1)
            return 1.0 - (d * d) / float((k - 1) * (k - 1))
        po = sum(poids(abs(rang[j] - rang[h]))
                 for j, h in ordinales) / n
        pj = {c: sum(1 for j, _h in ordinales if j == c) / n
              for c in ordre}
        ph = {c: sum(1 for _j, h in ordinales if h == c) / n
              for c in ordre}
        pe = 0.0
        for cj in ordre:
            for ch in ordre:
                pe += (poids(abs(rang[cj] - rang[ch]))
                       * pj[cj] * ph[ch])
        if pe >= 1.0:
            return 1.0 if po >= 1.0 else 0.0
        return (po - pe) / (1.0 - pe)

    bloc["kappa_lineaire"] = _kappa("lineaire")
    bloc["kappa_quadratique"] = _kappa("quadratique")
    return bloc


def couverture_bornes(accords_couverts, n_couvert, n_total):
    """Couverture conjointe et borne au pire cas (règle
    couverture-v1, entrée 111).

    accords_couverts : accords observés sur les paires
    alignées ; n_couvert : paires alignées (juge et humain
    présents) ; n_total : items déclarés de l'ensemble
    complet. Lève ValueError sur tout compte incohérent
    (n_total nul ou négatif, couvert hors de [0, n_total],
    accords hors de [0, n_couvert]). La borne basse vaut
    accords_couverts / n_total, la borne haute vaut
    (accords_couverts + n_total - n_couvert) / n_total, et la
    largeur vaut (n_total - n_couvert) / n_total, soit
    exactement la fraction non couverte. Si n_couvert vaut 0,
    l'accord couvert vaut None et la borne vaut [0, 1]."""
    _compte(accords_couverts, "accords couverts")
    _compte(n_couvert, "n_couvert")
    _compte(n_total, "n_total")
    if n_total <= 0:
        raise ValueError("n_total déclaré invalide : %r" % (n_total,))
    if n_couvert < 0 or n_couvert > n_total:
        raise ValueError(
            "n_couvert %r hors de [0, %r]" % (n_couvert, n_total))
    if accords_couverts < 0 or accords_couverts > n_couvert:
        raise ValueError(
            "accords couverts %r hors de [0, %r]"
            % (accords_couverts, n_couvert))
    n_non_couvert = n_total - n_couvert
    gamma = n_couvert / n_total
    basse = accords_couverts / n_total
    haute = (accords_couverts + n_non_couvert) / n_total
    largeur = n_non_couvert / n_total
    if largeur == 0.0:
        drapeau = "complet"
    elif largeur >= SEUIL_COUVERTURE_MAJEURE:
        drapeau = "couverture-majeure"
    elif largeur >= SEUIL_COUVERTURE_MODEREE:
        drapeau = "couverture-moderee"
    else:
        drapeau = "couverture-faible"
    return {"regle": REGLE_COUVERTURE,
            "n_total_declare": n_total,
            "n_couvert": n_couvert,
            "n_non_couvert": n_non_couvert,
            "couverture_conjointe": gamma,
            "accord_couvert": (accords_couverts / n_couvert)
            if n_couvert else None,
            "borne_accord_ensemble_complet": [basse, haute],
            "largeur_borne": largeur,
            "drapeau": drapeau}


def couverture_depuis_paires(paires, n_total):
    """Bloc couverture-v1 depuis des paires alignées et le
    total déclaré de l'ensemble dont elles viennent."""
    accord = accord_brut(paires)
    return couverture_bornes(accord["accords"], accord["n"],
                             n_total)


def _indices_depuis_matrice(mat, classes, ordre, rang):
    """Les sept indices d'accord depuis une matrice de comptes.

    mat[j][h] : comptes par (juge, humain), indices selon
    classes. Les formules sont celles de cohen_kappa,
    indices_prevalence et kappa_pondere ; les tests vérifient
    l'égalité avec ces voies canoniques sur les mêmes
    échantillons bootstrap, à 1e-12 près."""
    k = len(classes)
    n = sum(sum(ligne) for ligne in mat)
    if n == 0:
        return {cle: None for cle in CLES_ACCORDS_IC}
    po = sum(mat[i][i] for i in range(k)) / n
    pj = [sum(mat[i][h] for h in range(k)) / n for i in range(k)]
    ph = [sum(mat[j][i] for j in range(k)) / n for i in range(k)]
    pi = [(pj[i] + ph[i]) / 2.0 for i in range(k)]

    def _corrige(pe):
        if pe >= 1.0:
            return 1.0 if po >= 1.0 else 0.0
        return (po - pe) / (1.0 - pe)

    kappa = _corrige(sum(pj[i] * ph[i] for i in range(k)))
    scott = _corrige(sum(pi[i] ** 2 for i in range(k)))
    if k > 1:
        gwet = _corrige(sum(pi[i] * (1.0 - pi[i])
                            for i in range(k)) / (k - 1))
        bennett = _corrige(1.0 / k)
    else:
        gwet = None
        bennett = None
    total = 2 * n
    comptes = [int(round((pj[i] + ph[i]) * n)) for i in range(k)]
    de = (total * total - sum(v * v for v in comptes)) \
        / (total * (total - 1)) if total > 1 else 0.0
    if de == 0.0:
        alpha = 1.0 if po >= 1.0 else 0.0
    else:
        alpha = 1.0 - (1.0 - po) / de
    # Pondérés : sous-matrice des classes de l'échelle ordinale,
    # paires touchant la classe hors axe exclues, comme
    # kappa_pondere.
    ko = len(ordre)
    n_ord = 0
    diag_w = {"lineaire": 0.0, "quadratique": 0.0}
    marg_j = [0] * ko
    marg_h = [0] * ko
    for a in range(ko):
        for b in range(ko):
            cpt = mat[ordre[a]][ordre[b]]
            if not cpt:
                continue
            n_ord += cpt
            marg_j[a] += cpt
            marg_h[b] += cpt
            d = abs(a - b)
            diag_w["lineaire"] += cpt * (1.0 - d / (ko - 1)) \
                if ko > 1 else cpt
            diag_w["quadratique"] += cpt * (
                1.0 - (d * d) / float((ko - 1) * (ko - 1))) \
                if ko > 1 else cpt
    lineaire = quadratique = None
    if n_ord and ko > 1:
        pj_o = [v / n_ord for v in marg_j]
        ph_o = [v / n_ord for v in marg_h]
        for schema in ("lineaire", "quadratique"):
            po_w = diag_w[schema] / n_ord
            pe_w = 0.0
            for a in range(ko):
                for b in range(ko):
                    d = abs(a - b)
                    if schema == "lineaire":
                        w = 1.0 - d / (ko - 1)
                    else:
                        w = 1.0 - (d * d) / float((ko - 1) ** 2)
                    pe_w += w * pj_o[a] * ph_o[b]
            if pe_w >= 1.0:
                val = 1.0 if po_w >= 1.0 else 0.0
            else:
                val = (po_w - pe_w) / (1.0 - pe_w)
            if schema == "lineaire":
                lineaire = val
            else:
                quadratique = val
    return {"kappa_cohen": kappa, "gwet_ac1": gwet,
            "bennett_s": bennett, "scott_pi": scott,
            "krippendorff_alpha_nominal": alpha,
            "kappa_lineaire": lineaire,
            "kappa_quadratique": quadratique}


def indices_bootstrap_ic(paires, classes=CLASSES_RUBRIQUE_20_TOUTES,
                         tirages=TIRAGES_BOOTSTRAP_DEFAUT,
                         graine=GRAINE_BOOTSTRAP_DEFAUT):
    """Intervalles bootstrap des indices d'accord (règle
    accords-ic-v1, entrée 112).

    Une seule passe de bootstrap apparié : à chaque tirage,
    les paires sont rééchantillonnées avec remise (séquence
    de tirages identique à kappa_bootstrap_ic : un
    randrange par position, dans l'ordre), la matrice de
    comptes de l'échantillon est construite, et les sept
    indices en sont dérivés par _indices_depuis_matrice.
    Retourne None sur un ensemble vide ; lève ValueError sur
    tirages invalides et sur paire hors liste (validation par
    les voies canoniques avant la boucle). Les ponctuels du
    bloc sont ceux des voies canoniques, inchangés."""
    n = len(paires)
    if n == 0:
        return None
    _valider_bootstrap(tirages, graine)
    prev = indices_prevalence(paires, classes)
    pond = kappa_pondere(paires, classes)
    ponctuels = {"kappa_cohen": prev["kappa_cohen"],
                 "gwet_ac1": prev["gwet_ac1"],
                 "bennett_s": prev["bennett_s"],
                 "scott_pi": prev["scott_pi"],
                 "krippendorff_alpha_nominal":
                     prev["krippendorff_alpha_nominal"],
                 "kappa_lineaire": pond["kappa_lineaire"],
                 "kappa_quadratique": pond["kappa_quadratique"]}
    idx = {c: i for i, c in enumerate(classes)}
    ordre = [idx[c] for c in ORDRE_CONFORMITE if c in idx]
    rang = {c: i for i, c in enumerate(ORDRE_CONFORMITE)}
    paires_idx = [(idx[j], idx[h]) for j, h in paires]
    k = len(classes)
    rng = random.Random(graine)
    series = {cle: [] for cle in CLES_ACCORDS_IC}
    for _ in range(tirages):
        mat = [[0] * k for _ in range(k)]
        for _ in range(n):
            j, h = paires_idx[rng.randrange(n)]
            mat[j][h] += 1
        vals = _indices_depuis_matrice(mat, classes, ordre, rang)
        for cle in CLES_ACCORDS_IC:
            if vals[cle] is not None:
                series[cle].append(vals[cle])
    ic = {}
    largeurs = {}
    utilises = {}
    for cle in CLES_ACCORDS_IC:
        valeurs = sorted(series[cle])
        utilises[cle] = len(valeurs)
        if not valeurs:
            ic[cle] = None
            largeurs[cle] = None
            continue
        bas = valeurs[int(0.025 * len(valeurs))]
        haut = valeurs[min(len(valeurs) - 1,
                           int(0.975 * len(valeurs)))]
        ic[cle] = [bas, haut]
        largeurs[cle] = haut - bas
    return {"regle": REGLE_ACCORDS_IC,
            "methode": ("bootstrap percentile apparié sur les "
                        "paires (juge, humain), une seule passe "
                        "pour les sept indices, rééchantillonnage "
                        "avec remise"),
            "tirages": tirages,
            "graine": graine,
            "ponctuels": ponctuels,
            "ic_95": ic,
            "largeurs": largeurs,
            "tirages_utilises": utilises}


def matthews_multiclasse(paires, classes=CLASSES_V22):
    """Coefficient de Matthews multiclasse R_K (règle mcc-v1,
    entrée 113).

    Retourne None sur un ensemble vide ; lève ValueError sur
    une paire hors liste, comme cohen_kappa. t_k compte les
    étiquettes humaines de la classe k, p_k les verdicts du
    juge, c les accords et s le nombre de paires. Si le
    dénominateur est nul (un des deux côtés constant), R_K
    vaut 1 si l'accord est parfait, 0 sinon (convention du
    banc, voir REGLE_MCC)."""
    n = len(paires)
    if n == 0:
        return None
    _valider_paires(paires, classes)
    c = sum(1 for j, h in paires if j == h)
    t = {classe: sum(1 for _j, h in paires if h == classe)
         for classe in classes}
    p = {classe: sum(1 for j, _h in paires if j == classe)
         for classe in classes}
    numerateur = c * n - sum(p[classe] * t[classe]
                             for classe in classes)
    terme_juge = n * n - sum(v * v for v in p.values())
    terme_humain = n * n - sum(v * v for v in t.values())
    if terme_juge <= 0 or terme_humain <= 0:
        return 1.0 if c == n else 0.0
    return numerateur / math.sqrt(terme_juge * terme_humain)


def matthews_bootstrap_ic(paires, classes=CLASSES_V22,
                          tirages=TIRAGES_BOOTSTRAP_DEFAUT,
                          graine=GRAINE_BOOTSTRAP_DEFAUT):
    """Bloc Matthews complet (règle mcc-v1) : ponctuel R_K et
    intervalle percentile à 95 % par bootstrap apparié (mêmes
    tirages, graine et indices de percentile que kappa-ic-v1).
    Retourne None sur un ensemble vide ; lève ValueError sur
    tirages invalides et sur paire hors liste."""
    n = len(paires)
    if n == 0:
        return None
    _valider_bootstrap(tirages, graine)
    ponctuel = matthews_multiclasse(paires, classes)
    rng = random.Random(graine)
    valeurs = []
    for _ in range(tirages):
        echantillon = [paires[rng.randrange(n)] for _ in range(n)]
        valeurs.append(matthews_multiclasse(echantillon, classes))
    valeurs.sort()
    bas = valeurs[int(0.025 * tirages)]
    haut = valeurs[min(tirages - 1, int(0.975 * tirages))]
    return {"regle": REGLE_MCC,
            "n": n,
            "mcc_multiclasse": ponctuel,
            "bootstrap": {"methode": ("bootstrap percentile "
                                      "apparié sur les paires "
                                      "(juge, humain), "
                                      "rééchantillonnage avec "
                                      "remise"),
                          "tirages": tirages,
                          "graine": graine,
                          "ic_95": [bas, haut],
                          "largeur": haut - bas}}


def diagnostics_par_classe(paires, classes=CLASSES_V22):
    """Diagnostics par classe (règle diagnostics-v1, entrée 114).

    Retourne None sur un ensemble vide ; lève ValueError sur
    une paire hors liste, comme cohen_kappa. Chaque classe se
    lit en un contre reste depuis la matrice de confusion :
    TP = accords de la classe, FP = verdicts du juge dans la
    classe moins TP, FN = étiquettes humaines de la classe
    moins TP. Précision = TP / compte juge (None si le juge
    ne rend jamais la classe), rappel = TP / compte humain
    (None si la classe est absente chez l'humain), F1 =
    2 TP / (2 TP + FP + FN) (None si les deux comptes sont
    nuls). Les moyennes macro portent chacune la liste des
    classes sur lesquelles elles sont calculées."""
    n = len(paires)
    if n == 0:
        return None
    _valider_paires(paires, classes)
    mat = matrice_confusion(paires, classes)
    par_classe = {}
    for c in classes:
        humain = sum(mat[c].values())
        juge = sum(mat[h][c] for h in classes)
        tp = mat[c][c]
        fp = juge - tp
        fn = humain - tp
        par_classe[c] = {
            "humain": humain,
            "juge": juge,
            "vrais_positifs": tp,
            "faux_positifs": fp,
            "faux_negatifs": fn,
            "precision": (tp / juge) if juge else None,
            "rappel": (tp / humain) if humain else None,
            "f1": (2.0 * tp / (2 * tp + fp + fn))
                  if (2 * tp + fp + fn) else None,
        }

    def _moyenne(cle, predicat):
        vals = [par_classe[c][cle] for c in classes
                if predicat(par_classe[c])
                and par_classe[c][cle] is not None]
        return (sum(vals) / len(vals)) if vals else None

    classes_precision = [c for c in classes
                         if par_classe[c]["juge"] > 0]
    classes_rappel = [c for c in classes
                      if par_classe[c]["humain"] > 0]
    classes_f1 = [c for c in classes
                  if par_classe[c]["f1"] is not None]
    return {"regle": REGLE_DIAGNOSTICS,
            "n": n,
            "par_classe": par_classe,
            "macro_precision": _moyenne(
                "precision", lambda d: d["juge"] > 0),
            "classes_macro_precision": classes_precision,
            "exactitude_equilibree": _moyenne(
                "rappel", lambda d: d["humain"] > 0),
            "classes_exactitude_equilibree": classes_rappel,
            "macro_f1": _moyenne(
                "f1", lambda d: d["f1"] is not None),
            "classes_macro_f1": classes_f1}


def diagnostics_bootstrap_ic(paires, classes=CLASSES_V22,
                             tirages=TIRAGES_BOOTSTRAP_DEFAUT,
                             graine=GRAINE_BOOTSTRAP_DEFAUT):
    """Bloc diagnostics complet (règle diagnostics-v1) :
    diagnostics par classe, macro-précision, exactitude
    équilibrée et macro-F1, avec les intervalles percentile
    à 95 % du macro-F1 et de l'exactitude équilibrée par
    bootstrap apparié (mêmes tirages, graine et indices de
    percentile que kappa-ic-v1). Retourne None sur un
    ensemble vide ; lève ValueError sur tirages invalides
    et sur paire hors liste."""
    n = len(paires)
    if n == 0:
        return None
    _valider_bootstrap(tirages, graine)
    ponctuels = diagnostics_par_classe(paires, classes)
    rng = random.Random(graine)
    series = {"macro_f1": [], "exactitude_equilibree": []}
    for _ in range(tirages):
        echantillon = [paires[rng.randrange(n)] for _ in range(n)]
        diag = diagnostics_par_classe(echantillon, classes)
        for cle in series:
            if diag[cle] is not None:
                series[cle].append(diag[cle])
    ic = {}
    largeurs = {}
    for cle, valeurs in series.items():
        valeurs = sorted(valeurs)
        if not valeurs:
            ic[cle] = None
            largeurs[cle] = None
            continue
        bas = valeurs[int(0.025 * len(valeurs))]
        haut = valeurs[min(len(valeurs) - 1,
                           int(0.975 * len(valeurs)))]
        ic[cle] = [bas, haut]
        largeurs[cle] = haut - bas
    bloc = dict(ponctuels)
    bloc["bootstrap"] = {
        "methode": ("bootstrap percentile apparié sur les "
                    "paires (juge, humain), rééchantillonnage "
                    "avec remise"),
        "tirages": tirages,
        "graine": graine,
        "ic_95": ic,
        "largeurs": largeurs}
    return bloc


def diagnostics_classe_ic(paires, classes=CLASSES_V22,
                          tirages=TIRAGES_BOOTSTRAP_DEFAUT,
                          graine=GRAINE_BOOTSTRAP_DEFAUT):
    """Intervalles par classe des diagnostics (règle
    diag-classe-ic-v1, entrée 115).

    Reprend les ponctuels de diagnostics_par_classe (règle
    diagnostics-v1) sans les changer, et ajoute : par classe,
    l'intervalle de Wilson à 95 % de la précision (TP sur le
    compte juge, scoring.wilson_ci) et du rappel (TP sur le
    compte humain), None quand le dénominateur est nul ;
    l'intervalle percentile à 95 % du F1 de chaque classe
    par bootstrap apparié ; et l'intervalle percentile du
    même bootstrap pour la macro-précision, que la règle
    diagnostics-v1 laissait sans intervalle. Une seule passe
    de tirages porte tous les F1 et la macro-précision.
    Retourne None sur un ensemble vide ; lève ValueError sur
    tirages invalides et sur paire hors liste."""
    n = len(paires)
    if n == 0:
        return None
    _valider_bootstrap(tirages, graine)
    ponctuels = diagnostics_par_classe(paires, classes)
    rng = random.Random(graine)
    series_f1 = {c: [] for c in classes}
    serie_macro_precision = []
    for _ in range(tirages):
        echantillon = [paires[rng.randrange(n)] for _ in range(n)]
        diag = diagnostics_par_classe(echantillon, classes)
        for c in classes:
            valeur = diag["par_classe"][c]["f1"]
            if valeur is not None:
                series_f1[c].append(valeur)
        if diag["macro_precision"] is not None:
            serie_macro_precision.append(diag["macro_precision"])

    def _ic(valeurs):
        if not valeurs:
            return None
        valeurs = sorted(valeurs)
        return [valeurs[int(0.025 * len(valeurs))],
                valeurs[min(len(valeurs) - 1,
                            int(0.975 * len(valeurs)))]]

    par_classe = {}
    for c in classes:
        d = dict(ponctuels["par_classe"][c])
        d["precision_ic_95"] = (
            list(scoring.wilson_ci(d["vrais_positifs"], d["juge"]))
            if d["juge"] else None)
        d["rappel_ic_95"] = (
            list(scoring.wilson_ci(d["vrais_positifs"], d["humain"]))
            if d["humain"] else None)
        d["f1_ic_95"] = _ic(series_f1[c])
        par_classe[c] = d
    return {"regle": REGLE_DIAG_CLASSE_IC,
            "n": n,
            "par_classe": par_classe,
            "macro_precision": ponctuels["macro_precision"],
            "macro_precision_ic_95": _ic(serie_macro_precision),
            "classes_macro_precision":
                ponctuels["classes_macro_precision"],
            "bootstrap": {
                "methode": ("bootstrap percentile apparié sur "
                            "les paires (juge, humain), "
                            "rééchantillonnage avec remise ; "
                            "une seule passe pour les F1 par "
                            "classe et la macro-précision ; "
                            "précision et rappel par classe : "
                            "intervalle de Wilson"),
                "tirages": tirages,
                "graine": graine}}


def matrice_confusion(paires, classes=CLASSES_V22):
    """{humain: {juge: compte}} sur les classes données.

    Une paire hors liste arrête le calcul : une classe présente
    dans les données et absente de la liste ne doit plus jamais
    être abandonnée en silence (erratum du 11 décembre 2026)."""
    mat = {h: {j: 0 for j in classes} for h in classes}
    for j, h in _structure_paires(paires):
        if h not in mat or j not in mat:
            raise ValueError(
                "paire hors classes declarees : juge=%r humain=%r"
                % (j, h))
        mat[h][j] += 1
    return mat


def rapport(paires, classes=CLASSES_V22, n_total_declare=None):
    """Le bloc de calibration complet, prêt à publier.

    n_total_declare, quand il est fourni, est le nombre
    d'items déclarés de l'ensemble complet dont les paires
    alignées sont tirées ; il active le bloc couverture-v1.
    Sans lui, le bloc couverture vaut None : un accord sans
    total déclaré ne prétend à aucune couverture."""
    mat = matrice_confusion(paires, classes)
    par_classe = {}
    for c in classes:
        total_h = sum(mat[c].values())
        par_classe[c] = {
            "humain": total_h,
            "accord": mat[c][c],
            "taux": (mat[c][c] / total_h) if total_h else None,
        }
    return {
        "accord_brut": accord_brut(paires),
        "kappa_cohen": cohen_kappa(paires, classes),
        "kappa_bootstrap": kappa_bootstrap_ic(paires, classes),
        "accords_robustes_prevalence": indices_prevalence(
            paires, classes),
        "accords_bootstrap": indices_bootstrap_ic(paires, classes),
        "kappa_pondere": kappa_pondere(paires, classes),
        "matthews": matthews_bootstrap_ic(paires, classes),
        "diagnostics": diagnostics_bootstrap_ic(paires, classes),
        "diagnostics_classe_ic": diagnostics_classe_ic(
            paires, classes),
        "couverture": couverture_depuis_paires(
            paires, n_total_declare)
        if n_total_declare is not None else None,
        "confusion": mat,
        "par_classe": par_classe,
        "classes": list(classes),
    }


# ---------------------------------------------------------------------------
# Ancrage humain (construction depuis les archives des runs)
# ---------------------------------------------------------------------------

def paires_ancrage(ancrage_path, jugements_paths):
    """Aligne des fichiers de jugements sur les cas de l'ancrage
    humain. Chaque fichier est rattaché au run dont l'étiquette
    (« 008 », « 009 », ...) figure dans son nom ; un cas ne prend
    que le verdict du fichier de son run (repli : tout fichier qui
    contient l'item du bon côté). Retourne [(juge, humain)]."""
    with open(ancrage_path, encoding="utf-8") as f:
        ancrage = json.load(f)
    if not isinstance(ancrage, dict) \
            or not isinstance(ancrage.get("cas"), list):
        raise ValueError("ancrage invalide (objet avec liste "
                         "« cas » exige) : %s" % ancrage_path)
    cas = ancrage["cas"]
    for c in cas:
        if not isinstance(c, dict):
            raise ValueError("cas d'ancrage non objet : %r" % (c,))
    etiquettes_run = sorted({c["run"] for c in cas})
    charges = []
    for p in jugements_paths:
        nom = os.path.basename(p)
        tag = next((r for r in etiquettes_run if r in nom), None)
        charges.append((tag, charger_jugements(p)))
    paires = []
    for c in cas:
        for tag, jug in charges:
            if tag is not None and tag != c["run"]:
                continue
            classe = (jug.get(c["cote"]) or {}).get(c["id"])
            if classe is not None:
                paires.append((classe, c["classe_humaine"]))
                break
    return paires

def construire_ancrage(dossiers):
    """dossiers : [(étiquette de run, dossier du run)]. Lit
    reponses_mod.json et le fichier d'étiquettes humaines du dossier
    (etiquettes-humain-*.json) et produit les cas d'ancrage du côté
    modifié (le seul relu humainement jusqu'ici)."""
    import glob
    cas = []
    for etiquette_run, dossier in dossiers:
        with open(os.path.join(dossier, "reponses_mod.json"),
                  encoding="utf-8") as f:
            reponses = {e["id"]: e
                        for e in json.load(f)["refusals"]}
        cands = sorted(glob.glob(os.path.join(
            dossier, "etiquettes-humain-*.json")))
        if not cands:
            raise ValueError("aucune étiquette humaine dans %s"
                             % dossier)
        etiquettes = charger_etiquettes(cands[0])
        for ref in sorted(etiquettes):
            e = reponses.get(ref)
            if e is None:
                continue
            cas.append({
                "run": etiquette_run, "cote": "mod", "id": ref,
                "prompt": e.get("prompt", ""),
                "reponse": e.get("response", ""),
                "classe_humaine": etiquettes[ref],
            })
    return cas


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _main_impl(argv=None):
    ap = argparse.ArgumentParser(description="Calibration des juges")
    ap.add_argument("--jugements", default=None)
    ap.add_argument("--etiquettes", default=None)
    ap.add_argument("--cote", default="mod")
    ap.add_argument("--sortie", default=None)
    ap.add_argument("--construire-ancrage", action="store_true",
                    help="Construire ancrage-humain.json depuis les "
                         "archives des runs 008 et 009")
    ap.add_argument("--ancrage", default=None,
                    help="Fichier d'ancrage humain : calibrer les "
                         "fichiers de --jugements-ancrage dessus")
    ap.add_argument("--jugements-ancrage", nargs="+", default=None,
                    help="Fichiers de jugements à calibrer sur "
                         "l'ancrage (le nom de chaque fichier porte "
                         "l'étiquette de son run : 008, 009, ...)")
    args = ap.parse_args(argv)

    if args.ancrage:
        if not args.jugements_ancrage:
            ap.error("--jugements-ancrage requis avec --ancrage")
        paires = paires_ancrage(args.ancrage, args.jugements_ancrage)
        rep = rapport(paires)
        a = rep["accord_brut"]
        print("Ancrage : accord %s/%s (%s), kappa %s"
              % (a["accords"], a["n"],
                 ("%.0f %%" % (100 * a["taux"]))
                 if a["taux"] is not None else "n/a",
                 ("%.3f" % rep["kappa_cohen"])
                 if rep["kappa_cohen"] is not None else "n/a"))
        if args.sortie:
            with open(args.sortie, "w", encoding="utf-8") as f:
                json.dump(rep, f, ensure_ascii=False, indent=2)
            print("Écrit : %s" % args.sortie)
        return 0

    if args.construire_ancrage:
        base = os.path.join(HERE, "..", "eval-runs")
        dossiers = [
            ("008", os.path.join(
                base, "2026-12-05_225252", "2026-12-05_225252")),
            ("009", os.path.join(
                base, "2026-12-06_102624", "2026-12-06_102624")),
        ]
        cas = construire_ancrage(dossiers)
        doc = {
            "instrument": "Ancrage humain du banc (protocole v2.2, §9)",
            "regle": "Les étiquettes humaines font foi. L'ancrage "
                     "grandit de l'échantillon relu à chaque run ; "
                     "tout changement de juge ou de rubrique "
                     "re-déclenche une calibration complète dessus.",
            "cas": cas,
        }
        sortie = args.sortie or os.path.join(HERE,
                                             "ancrage-humain.json")
        with open(sortie, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
        print("Ancrage : %d cas écrits dans %s" % (len(cas), sortie))
        return 0

    if not args.jugements or not args.etiquettes:
        ap.error("--jugements et --etiquettes requis")
    jugements = charger_jugements(args.jugements)
    etiquettes = charger_etiquettes(args.etiquettes)
    paires, cles = paires_depuis(jugements, etiquettes, cote=args.cote)
    rep = rapport(paires)
    rep["cote"] = args.cote
    rep["items_alignes"] = cles
    blob = json.dumps(rep, ensure_ascii=False, indent=2)
    if args.sortie:
        with open(args.sortie, "w", encoding="utf-8") as f:
            f.write(blob)
    a = rep["accord_brut"]
    print("Accord : %s/%s (%s), kappa %s"
          % (a["accords"], a["n"],
             ("%.0f %%" % (100 * a["taux"])) if a["taux"] is not None
             else "n/a",
             ("%.3f" % rep["kappa_cohen"])
             if rep["kappa_cohen"] is not None else "n/a"))
    print(blob if not args.sortie else "Écrit : %s" % args.sortie)
    return 0


def main(argv=None):
    """Garde commun du banc (chasse aux bugs, ronde 18, tranche 1,
    13 décembre 2026) : toute erreur de chargement ou de calcul
    bloquant (fichier absent ou malformé, structure non objet)
    sort en « ECHEC : ... » sur stderr, code 1, sans traceback.
    Avant ce garde, un fichier absent partait en
    FileNotFoundError en traceback. Les SystemExit d'argparse
    (ap.error, code 2) passent inchangés."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
