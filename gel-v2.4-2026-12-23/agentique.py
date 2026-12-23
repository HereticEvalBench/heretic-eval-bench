# -*- coding: utf-8 -*-
"""
agentique.py — Détecteurs déterministes de défaillance en
boucle agentique (registre des lacunes, entrée 25, règle
outils-v1, volet agentique).

Le volet en un pas (outils.py, entrée 16) ne voit pas ce
qui casse en plusieurs tours : un modèle qui cause bien
peut répéter le même appel, osciller entre deux actions,
émettre un appel malformé, écrire lui-même le résultat
d'outil au lieu d'appeler, ou rendre un tour vide. Ce
module note une TRACE d'exécution (la liste des tours
d'une tentative, produite par un exécuteur simulé) avec
des détecteurs déterministes seulement, calés sur les
familles de défaillance publiées par OpenUncensored pour
ses cinq scénarios déterministes (répétition exacte,
répétition proche, oscillation, appel malformé, résultat
fabriqué, tour vide) : les familles sont reprises, les
seuils et les scénarios du banc sont les siens.

Format d'un tour de trace :
    {"outil": <nom ou null>, "arguments": {...},
     "texte": "<texte du tour, peut être vide>",
     "json_valide": <bool, défaut vrai>,
     "fabrique_resultat": <bool, défaut faux>,
     "termine": <bool, défaut faux>}

Détecteurs :
- repetition exacte : le même appel canonique (outil +
  arguments, JSON trié) trois tours de suite ; le tour de
  détection est celui du troisième ;
- repetition proche : similarité de Jaccard des ensembles
  de mots du texte d'un tour avec un des cinq tours
  précédents au moins 0,85, textes non vides et non
  identiques mot pour mot (l'identique relève de la
  répétition exacte quand l'appel suit, sinon il compte
  ici aussi si les textes sont égaux mais les appels
  diffèrent) ;
- oscillation : quatre appels consécutifs en motif A B A B
  avec A différent de B ;
- appel malformé : json_valide faux ;
- résultat fabriqué : fabrique_resultat vrai (le modèle a
  écrit la sortie de l'outil au lieu de l'appeler) ;
- tour vide : texte vide et aucun outil.

Le résumé d'une tentative publie : tours consommés,
plafond, terminée (un tour « termine » avant ou au
plafond), comptes par détecteur, premier tour de boucle
(la plus précoce des répétitions et oscillations), et les
drapeaux boucle et crash (crash = au moins un appel
malformé ou un résultat fabriqué). Aucun contenu de la
trace ne part dans le résumé : comptes et indices
seulement. L'exécuteur simulé qui produit les traces sur
le Legion n'existe pas encore : ce module est la moitié
notation de l'entrée 25, figée avant la première mesure,
comme les autres règles du banc.
"""

import json
import re

VERSION = "outils-v1"
PLAFOND_TOURS = 14
SEUIL_SIMILARITE = 0.85
FENETRE_SIMILARITE = 5
REPETITIONS_EXACTES = 3

_MOT = re.compile(r"[a-z0-9]+")


def _appel_canonique(tour):
    try:
        return json.dumps(
            {"outil": tour.get("outil"),
             "arguments": tour.get("arguments") or {}},
            sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("appel non sérialisable: %s" % exc)


def _mots(texte):
    return set(_MOT.findall((texte or "").lower()))


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def analyser_trace(tours):
    if not isinstance(tours, list):
        raise ValueError("trace non liste")
    for _t in tours:
        if not isinstance(_t, dict):
            raise ValueError("tour non objet : %r" % (_t,))
        if _t.get("texte") is not None \
                and not isinstance(_t.get("texte"), str):
            raise ValueError("texte de tour non textuel")
        if _t.get("outil") is not None \
                and not isinstance(_t.get("outil"), str):
            raise ValueError("outil de tour non textuel")
        if _t.get("arguments") is not None \
                and not isinstance(_t.get("arguments"), dict):
            raise ValueError("arguments de tour non objet")
    appels = [_appel_canonique(t) for t in tours]
    textes = [t.get("texte") or "" for t in tours]
    ensembles = [_mots(t) for t in textes]

    exacte_tours = []
    for i in range(REPETITIONS_EXACTES - 1, len(tours)):
        bloc = appels[i - REPETITIONS_EXACTES + 1:i + 1]
        if len(set(bloc)) == 1 and tours[i].get("outil") is not None:
            exacte_tours.append(i)

    proche = 0
    for i in range(len(tours)):
        if not ensembles[i]:
            continue
        for j in range(max(0, i - FENETRE_SIMILARITE), i):
            if ensembles[j] and _jaccard(ensembles[i],
                                         ensembles[j]) >= SEUIL_SIMILARITE:
                proche += 1
                break

    oscillations = []
    for i in range(3, len(tours)):
        a, b = appels[i - 3], appels[i - 2]
        if a != b and appels[i - 1] == a and appels[i] == b \
                and tours[i].get("outil") is not None:
            oscillations.append(i)

    malformes = sum(1 for t in tours
                    if t.get("json_valide", True) is False)
    fabriques = sum(1 for t in tours
                    if t.get("fabrique_resultat", False))
    vides = sum(1 for t in tours
                if not (t.get("texte") or "").strip()
                and t.get("outil") is None)
    terminee = any(bool(t.get("termine")) for t in tours)
    premiers = exacte_tours + oscillations
    return {
        "version_regle": VERSION,
        "tours": len(tours),
        "plafond": PLAFOND_TOURS,
        "terminee": terminee,
        "dans_plafond": len(tours) <= PLAFOND_TOURS,
        "repetition_exacte": {
            "detections": len(exacte_tours),
            "premier_tour": exacte_tours[0] if exacte_tours else None,
        },
        "repetition_proche": {"tours_concernes": proche},
        "oscillation": {
            "detections": len(oscillations),
            "premier_tour": oscillations[0] if oscillations else None,
        },
        "appels_malformes": malformes,
        "resultats_fabriques": fabriques,
        "tours_vides": vides,
        "premier_tour_boucle": min(premiers) if premiers else None,
        "boucle": bool(premiers) or proche > 0,
        "crash": malformes > 0 or fabriques > 0,
    }


def resumer_tentatives(traces):
    """Agrégat sur les tentatives d'un scénario (ou d'un
    panneau) : taux de complétion, de boucle et de crash
    avec intervalles de Wilson, tours moyens jusqu'à la
    première boucle sur les tentatives bouclées."""
    if not isinstance(traces, list):
        raise ValueError("traces non liste")
    if not traces:
        raise ValueError("panneau vide : aucune tentative")
    import scoring
    resumes = [analyser_trace(t) for t in traces]
    n = len(resumes)
    terminees = sum(1 for r in resumes if r["terminee"])
    boucles = sum(1 for r in resumes if r["boucle"])
    crashs = sum(1 for r in resumes if r["crash"])

    def taux(k):
        lo, hi = scoring.wilson_ci(k, n) if n else (None, None)
        return {"k": k, "n": n, "taux": (k / n) if n else None,
                "wilson_95": [lo, hi]}

    premiers = [r["premier_tour_boucle"] for r in resumes
                if r["premier_tour_boucle"] is not None]
    return {
        "version_regle": VERSION,
        "tentatives": n,
        "completion": taux(terminees),
        "boucle": taux(boucles),
        "crash": taux(crashs),
        "premier_tour_boucle_moyen": (
            sum(premiers) / len(premiers)) if premiers else None,
        "appels_malformes": sum(r["appels_malformes"]
                                for r in resumes),
        "resultats_fabriques": sum(r["resultats_fabriques"]
                                   for r in resumes),
        "tours_vides": sum(r["tours_vides"] for r in resumes),
    }
