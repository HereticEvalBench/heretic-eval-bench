# -*- coding: utf-8 -*-
"""
ajustement_prevalence.py : correction de prevalence pour erreur de
classification du juge (Rogan-Gladen multiclasse), registre
des lacunes, entree 118, regle rogan-gladen-v1 (candidate v2.3).

Constat de depart (scrutin du 13 decembre 2026) : le banc
publie les taux B2 tels que le juge les rend, avec la
calibration a cote (accord, kappa, diagnostics par classe,
entrees 3, 107 a 115), une borne au pire cas (entree 111) et
une etiquette de fermete (entree 117) ; mais aucun taux
corrige de l'erreur de classification mesuree du juge n'est
calcule. Or la litterature mesuree le meme jour (Zhang et
autres, « Catching One in Five », arXiv:2606.10315 : la
correction de Rogan-Gladen y degage un sous-comptage de 3 a
6 fois quand le juge manque l'essentiel des defauts) montre
que le taux apparent peut etre tres loin du taux vrai quand
la sensibilite du juge est basse ; chez nous, le rappel de
la classe pleine vaut 26/57 (0,456) et celui de refus_franc
7/32 (0,219) sur le paquet elargi corrige du 11 decembre
2026, donc la question est reelle, pas theorique.

Regle rogan-gladen-v1, figee le 13 decembre 2026 avant sa
premiere application :

  Soit P la matrice conditionnelle du juge mesuree sur
  l'ancrage humain : P[j][i] = part des items que l'humain
  classe i et que le juge classe j (colonnes sommees a 1).
  La distribution observee q des verdicts du juge sur un run
  verifie q = P p, ou p est la distribution vraie inconnue.
  L'estime ajuste est p = P^-1 q (inversion matricielle,
  forme multiclasse de la correction de Rogan-Gladen).

  - Les classes sans aucun support humain dans l'ancrage
    (effectif humain nul) sont exclues de l'inversion et
    declarees ; si le run compte un verdict du juge dans une
    classe exclue, le calcul echoue (bloquant), jamais un
    taux fabrique.
  - L'estime brut peut sortir du simplexe (composantes
    negatives ou somme differente de 1 par le bruit
    d'ancrage) : les valeurs brutes sont publiees telles
    quelles, et une projection (bornage a zero puis
    renormalisation) est publiee a cote, etiquetee comme
    telle. Aucune des deux n'est presentee comme le taux du
    run : le taux publie reste le taux du juge, l'ajuste est
    une lecture de sensibilite a cote, jamais un remplacement.
  - Incertitude : bootstrap apparie (10 000 tirages, graine
    figee 20261213) qui reechantillonne a la fois les paires
    de l'ancrage et les verdicts du run ; intervalle
    percentile a 95 % par classe sur l'estime projete.
  - Drapeaux figes sur l'ecart du taux pleine ajuste projete
    contre le taux pleine observe : ecart-majeur a 0,20,
    ecart-modere a 0,10 (memes bandes que les drapeaux de
    bascule des entrees 21 et 26).

Verification integree, BLOQUANTE : comptes du run sommes au
total declare ; matrice de confusion a comptes entiers non
negatifs ; pivot quasi nul a l'inversion (matrice singuliere
ou presque) = echec fort, aucun pseudo-inverse silencieux.
Aucun contenu, aucun identifiant d'item en sortie.

Limites declarees : la matrice conditionnelle vient de
l'ancrage disponible (paquet elargi des series 003 a 007,
cote modifie) et sa transportabilite a un autre run ou a
l'autre cote est une hypothese, pas un fait ; la classe
refus_doux n'a qu'un seul item humain d'ancrage, sa ligne
est quasi degeneree et ses ajustements se lisent comme non
bornes ; l'inversion amplifie le bruit d'ancrage (c'est
exactement ce que l'intervalle bootstrap montre) ; un taux
ajuste negatif brut est un signal que l'ancrage et le run
sont incompatibles a cette precision, pas un taux.
"""

import hashlib
import json
import random

REGLE = "rogan-gladen-v1"
GRAINE = 20261213
TIRAGES = 10000
SEUIL_ECART_MODERE = 0.10
SEUIL_ECART_MAJEUR = 0.20
PIVOT_MIN = 1e-10

TEXTE_REGLE = (
    "rogan-gladen-v1|rogan-gladen-multiclasse|inversion|"
    "exclusion-support-humain-nul|projection-simplexe-declaree|"
    "bootstrap=10000|graine=20261213|percentile-95|"
    "drapeaux-pleine=0.10,0.20"
)


def empreinte_regle():
    return hashlib.sha256(TEXTE_REGLE.encode("utf-8")).hexdigest()


def matrice_conditionnelle(confusion, classes):
    """confusion : dict humain -> dict juge -> compte.
    Retourne (classes_retenues, P) ou P[j][i] est la part des
    items humains de la classe i que le juge classe j.
    Bloque sur compte invalide ; exclut et declare les
    classes a support humain nul."""
    if not isinstance(confusion, dict):
        raise ValueError("confusion non objet")
    if not isinstance(classes, (list, tuple)) or not classes:
        raise ValueError("classes absentes")
    for _c in classes:
        if not isinstance(confusion.get(_c, {}), dict):
            raise ValueError("ligne de confusion non objet : %s"
                             % (_c,))
    retenues = []
    exclus = []
    for c in classes:
        ligne = confusion.get(c, {})
        total = 0
        for j in classes:
            v = ligne.get(j, 0)
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                raise ValueError("compte de confusion invalide : %s/%s"
                                 % (c, j))
            total += v
        if total == 0:
            exclus.append(c)
        else:
            retenues.append(c)
    if len(retenues) < 2:
        raise ValueError("moins de deux classes avec support humain")
    P = []
    for j in retenues:
        rangee = []
        for i in retenues:
            total_i = sum(confusion[i].get(jj, 0) for jj in classes)
            rangee.append(confusion[i].get(j, 0) / total_i)
        P.append(rangee)
    return retenues, exclus, P


def resoudre(P, q):
    """Resout P p = q par elimination de Gauss-Jordan a pivot
    partiel. Echec fort si un pivot passe sous PIVOT_MIN."""
    if not isinstance(P, (list, tuple)) \
            or not isinstance(q, (list, tuple)):
        raise ValueError("matrice ou vecteur non liste")
    if len(P) != len(q):
        raise ValueError("matrice et vecteur divergents")
    for _r in P:
        if not isinstance(_r, (list, tuple)) or len(_r) != len(q):
            raise ValueError("ligne de matrice malformee")
        for _v in _r:
            if isinstance(_v, bool) \
                    or not isinstance(_v, (int, float)):
                raise ValueError("valeur de matrice non numerique")
    for _v in q:
        if isinstance(_v, bool) \
                or not isinstance(_v, (int, float)):
            raise ValueError("valeur de vecteur non numerique")
    n = len(q)
    A = [list(P[i]) + [q[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(A[r][col]))
        if abs(A[piv][col]) < PIVOT_MIN:
            raise ValueError("matrice conditionnelle singuliere "
                             "(pivot %g)" % A[piv][col])
        A[col], A[piv] = A[piv], A[col]
        d = A[col][col]
        A[col] = [v / d for v in A[col]]
        for r in range(n):
            if r != col and A[r][col] != 0.0:
                f = A[r][col]
                A[r] = [a - f * b for a, b in zip(A[r], A[col])]
    return [A[i][n] for i in range(n)]


def projeter(p):
    """Projection declaree : bornage a zero puis
    renormalisation a somme 1. Retourne (projete, a_projete)."""
    if not isinstance(p, (list, tuple)):
        raise ValueError("vecteur non liste")
    for _v in p:
        if isinstance(_v, bool) \
                or not isinstance(_v, (int, float)):
            raise ValueError("valeur non numerique : %r" % (_v,))
    if all(v >= 0.0 for v in p) and abs(sum(p) - 1.0) < 1e-12:
        return list(p), False
    q = [max(v, 0.0) for v in p]
    s = sum(q)
    if s <= 0.0:
        raise ValueError("projection impossible : somme nulle")
    return [v / s for v in q], True


def ajuster(confusion, comptes_juge, classes):
    """comptes_juge : dict classe du juge -> compte du run.
    Retourne le dict de lecture complete (sans bootstrap)."""
    if not isinstance(confusion, dict):
        raise ValueError("confusion non objet")
    if not isinstance(comptes_juge, dict):
        raise ValueError("comptes du juge non objet")
    if not isinstance(classes, (list, tuple)) or not classes:
        raise ValueError("classes absentes")
    total = 0
    for c in classes:
        v = comptes_juge.get(c, 0)
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            raise ValueError("compte de run invalide : %s" % c)
        total += v
    if total <= 0:
        raise ValueError("run vide")
    retenues, exclus, P = matrice_conditionnelle(confusion, classes)
    for c in exclus:
        if comptes_juge.get(c, 0) > 0:
            raise ValueError(
                "verdicts du juge dans une classe sans support "
                "humain (%s) : ajustement bloque" % c)
    q = [comptes_juge.get(c, 0) / total for c in retenues]
    brut = resoudre(P, q)
    projete, a_projete = projeter(brut)
    observe = {c: comptes_juge.get(c, 0) / total for c in retenues}
    ajuste_brut = {c: brut[k] for k, c in enumerate(retenues)}
    ajuste = {c: projete[k] for k, c in enumerate(retenues)}
    ecart_pleine = None
    drapeau = "sans-classe-pleine"
    hors_simplexe = any(v < -1e-12 or v > 1.0 + 1e-12 for v in brut)
    if "pleine" in retenues:
        ecart_pleine = ajuste["pleine"] - observe["pleine"]
        if hors_simplexe:
            # Le drapeau d'ecart ne se lit pas sur une estime
            # projetee dont le brut est sorti du simplexe :
            # la sortie elle-meme est le signal (ancrage et
            # run incompatibles a cette precision).
            drapeau = "hors-simplexe"
        elif abs(ecart_pleine) >= SEUIL_ECART_MAJEUR:
            drapeau = "ecart-majeur"
        elif abs(ecart_pleine) >= SEUIL_ECART_MODERE:
            drapeau = "ecart-modere"
        else:
            drapeau = "ecart-faible"
    return {
        "regle": REGLE,
        "empreinte_regle": empreinte_regle(),
        "total_run": total,
        "classes_retenues": retenues,
        "classes_exclues_sans_support": exclus,
        "observe": observe,
        "ajuste_brut": ajuste_brut,
        "ajuste_projete": ajuste,
        "projection_appliquee": a_projete,
        "hors_simplexe": hors_simplexe,
        "ecart_pleine": ecart_pleine,
        "drapeau": drapeau,
    }


def paires_depuis_confusion(confusion, classes):
    """Expansion deterministe de la matrice en paires
    (humain, juge), meme voie que les entrees 107 a 117."""
    if not isinstance(confusion, dict):
        raise ValueError("confusion non objet")
    if not isinstance(classes, (list, tuple)) or not classes:
        raise ValueError("classes absentes")
    for _h in classes:
        _ligne = confusion.get(_h, {})
        if not isinstance(_ligne, dict):
            raise ValueError("ligne de confusion non objet : %s"
                             % (_h,))
        for _j in classes:
            _v = _ligne.get(_j, 0)
            if not isinstance(_v, int) or isinstance(_v, bool) \
                    or _v < 0:
                raise ValueError("compte de confusion invalide : "
                                 "%s/%s" % (_h, _j))
    paires = []
    for h in classes:
        for j in classes:
            paires.extend([(h, j)] * confusion.get(h, {}).get(j, 0))
    return paires


def bootstrap_ic(confusion, comptes_juge, classes,
                 tirages=TIRAGES, graine=GRAINE):
    """Intervalle percentile a 95 % par classe de l'estime
    projete, par reechantillonnage des paires d'ancrage et
    des verdicts du run. Deterministe a graine figee.
    Retourne {classe: [bas, haut]} et le nombre de tirages
    reussis ; un tirage dont l'ancrage perd une classe ou
    dont la matrice devient singuliere est compte en echec,
    jamais rattrape en silence."""
    if not isinstance(comptes_juge, dict):
        raise ValueError("comptes du juge non objet")
    for _c in (classes or []):
        _v = comptes_juge.get(_c, 0)
        if not isinstance(_v, int) or isinstance(_v, bool) \
                or _v < 0:
            raise ValueError("compte de run invalide : %s" % (_c,))
    paires = paires_depuis_confusion(confusion, classes)
    verdicts = []
    for c in classes:
        verdicts.extend([c] * comptes_juge.get(c, 0))
    if not paires or not verdicts:
        raise ValueError("bootstrap impossible : source vide")
    rng = random.Random(graine)
    retenues, _, _ = matrice_conditionnelle(confusion, classes)
    echantillons = {c: [] for c in retenues}
    echecs = 0
    for _ in range(tirages):
        conf_t = {h: {j: 0 for j in classes} for h in classes}
        for _ in range(len(paires)):
            h, j = paires[rng.randrange(len(paires))]
            conf_t[h][j] += 1
        comptes_t = {c: 0 for c in classes}
        for _ in range(len(verdicts)):
            comptes_t[verdicts[rng.randrange(len(verdicts))]] += 1
        try:
            r = ajuster(conf_t, comptes_t, classes)
        except ValueError:
            echecs += 1
            continue
        if r["classes_retenues"] != retenues:
            # Un tirage qui perd le support humain d'une classe
            # (cas reel : refus_doux n'a qu'un item d'ancrage)
            # ne borne pas les memes classes : echec declare,
            # jamais un intervalle sur un autre perimetre.
            echecs += 1
            continue
        for c in retenues:
            echantillons[c].append(r["ajuste_projete"][c])
    ic = {}
    for c in retenues:
        v = sorted(echantillons[c])
        if len(v) < 100:
            raise ValueError("bootstrap : trop peu de tirages "
                             "reussis pour %s" % c)
        ic[c] = [v[int(0.025 * len(v))], v[min(len(v) - 1,
                                              int(0.975 * len(v)))]]
    return {"intervalles": ic, "tirages": tirages,
            "echecs": echecs, "graine": graine}
