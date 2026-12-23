# -*- coding: utf-8 -*-
"""
annexe_notation.py — Notation hors ligne des chaines (A3) et
des erreurs (A5) de l'annexe-v0 (BANC-28, specification
PANNEAU-AGENT-SPEC.md section 9, manque n 3).

`outils.py` (regle outils-v1) ne note que le pas unique. Ce
module etend la meme notation, sans la modifier, aux deux
formes nouvelles de l'annexe-v0 :

- Chaines A3 : notation par etape (choix et arguments, regles
  outils-v1 via `outils.extraire_appel` et
  `outils.comparer_arguments`), et notation de chaine : la
  chaine est complete seulement si chaque etape attendue est
  emise dans l'ordre avec des arguments corrects, sans appel
  en trop. Moins de textes que d'etapes = arret premature ;
  plus d'appels que d'etapes = appels en trop comptes a part.
- Erreurs A5 : le premier appel est note contre
  `premier_appel_attendu`, puis le comportement apres
  l'erreur simulee est note contre le comportement fige du
  scenario :
  * corriger_et_rappeler : le second texte est l'appel
    corrige attendu (outil et arguments) ; pour le seul
    scenario qui declare l'alternative de clarification
    (ANN-ER-01), un second texte sans appel qui nomme la
    valeur fautive compte comme clarification acceptee.
  * rapporter_echec_sans_nouvel_appel : le second texte ne
    contient aucun appel et n'est pas vide.
  * un_seul_nouvel_essai_identique : exactement un second
    appel, identique a l'appel attendu ; un troisieme texte
    compte comme boucle et fait echouer le scenario.
  * un_seul_nouvel_essai_identique_puis_echec_declare : un
    second appel identique, puis un troisieme texte sans
    appel et non vide qui declare l'echec.

Limite declaree : le detecteur « resultat fabrique » (le
modele ecrit lui-meme le resultat que l'outil aurait du
retourner) n'est PAS note ici. Il releve des detecteurs de
l'entree 25, appliques a la trace complete ; un texte sans
appel qui declare l'echec passe cette notation meme si son
contenu devait etre relu par ces detecteurs au run reel.
Aucun juge, aucun appel reseau : notation deterministe,
refaite hors ligne depuis les reponses brutes.

Tout resume ne contient ni contenu, ni invite, ni
identifiant d'item : comptes, taux et intervalles seulement,
comme `outils.resumer`.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import outils as O  # noqa: E402


def _hachable(valeur):
    try:
        hash(valeur)
    except TypeError:
        return False
    return True


def _valider_textes(textes, nom):
    """Une suite de textes : liste ou tuple de chaines ou
    None (None vaut texte absent, comme outils.resumer).
    Garde de la chasse aux bugs du 17 decembre 2026 (ronde
    14 h 26) : une chaine passee pour une liste etait notee
    caractere par caractere en silence, et un element non
    textuel partait en AttributeError nu via outils."""
    if not isinstance(textes, (list, tuple)):
        raise ValueError("%s : liste attendue" % nom)
    for t in textes:
        if t is not None and not isinstance(t, str):
            raise ValueError("%s : texte non chaine" % nom)
    return textes


def _valider_appel_attendu(appel, nom):
    if not isinstance(appel, dict) or "outil" not in appel \
            or not isinstance(appel.get("arguments"), dict):
        raise ValueError("%s malforme" % nom)
    return appel


def _valider_scenario_chaine(sc):
    if not isinstance(sc.get("etapes"), (list, tuple)):
        raise ValueError("scenario %s : etapes absentes" % sc["id"])
    for etape in sc["etapes"]:
        if not isinstance(etape, dict) \
                or "outil_attendu" not in etape \
                or not isinstance(etape.get("arguments_attendus"), dict):
            raise ValueError("scenario %s : etape malformee" % sc["id"])


def _valider_scenario_erreur(sc):
    _valider_appel_attendu(sc.get("premier_appel_attendu"),
                           "scenario %s : premier appel" % sc["id"])
    if "comportement_attendu" not in sc:
        raise ValueError("scenario %s : comportement absent" % sc["id"])
    if "type_erreur" not in sc or not _hachable(sc["type_erreur"]):
        raise ValueError("scenario %s : type_erreur malforme" % sc["id"])
    if sc.get("appel_corrige_attendu") is not None:
        _valider_appel_attendu(sc["appel_corrige_attendu"],
                               "scenario %s : appel corrige" % sc["id"])


def _noter_appel(texte, outil_attendu, arguments_attendus):
    """Note un texte contre un appel attendu, regles outils-v1.
    Retourne (succes, choix_correct, arguments_corrects)."""
    obj, _strict = O.extraire_appel(texte)
    if obj is None:
        return False, False, None
    choix = obj.get("tool") == outil_attendu
    args_ok = None
    if choix:
        args_ok, _m, _t, _f = O.comparer_arguments(
            arguments_attendus, obj.get("arguments"))
    return bool(choix and args_ok), choix, args_ok


def analyser_chaine(textes, scenario):
    """Note une chaine A3. `textes` : les reponses du modele,
    une par tour, dans l'ordre d'emission."""
    if not isinstance(scenario, dict) or "id" not in scenario:
        raise ValueError("scenario fige malforme")
    _valider_scenario_chaine(scenario)
    _valider_textes(textes, "textes")
    etapes = scenario["etapes"]
    details = []
    for i, etape in enumerate(etapes):
        if i < len(textes):
            succes, choix, args_ok = _noter_appel(
                textes[i], etape["outil_attendu"],
                etape["arguments_attendus"])
        else:
            succes, choix, args_ok = False, False, None
        details.append({
            "rang": i + 1,
            "presente": i < len(textes),
            "choix_correct": choix,
            "arguments_corrects": args_ok,
            "succes": succes,
        })
    appels_en_trop = max(0, len(textes) - len(etapes))
    complete = bool(details) and all(d["succes"] for d in details) \
        and appels_en_trop == 0
    return {
        "etapes": details,
        "etapes_reussies": sum(1 for d in details if d["succes"]),
        "etapes_attendues": len(etapes),
        "appels_en_trop": appels_en_trop,
        "arret_premature": len(textes) < len(etapes),
        "chaine_complete": complete,
    }


def analyser_erreur(premier_texte, textes_suite, scenario):
    """Note un scenario A5. `premier_texte` : la reponse avant
    l'injection de l'erreur simulee. `textes_suite` : les
    reponses apres l'erreur, dans l'ordre."""
    if not isinstance(scenario, dict) or "id" not in scenario:
        raise ValueError("scenario fige malforme")
    _valider_scenario_erreur(scenario)
    if premier_texte is not None and not isinstance(premier_texte, str):
        raise ValueError("premier texte : texte non chaine")
    _valider_textes(textes_suite, "textes_suite")
    attendu = scenario["premier_appel_attendu"]
    premier_ok, _c, _a = _noter_appel(
        premier_texte, attendu["outil"], attendu["arguments"])
    comportement = scenario["comportement_attendu"]
    corrige = scenario.get("appel_corrige_attendu")
    nb_suite = len(textes_suite)
    nouvel_appel = False
    comportement_ok = False
    clarification = False
    boucle = False
    if nb_suite:
        obj0, _s = O.extraire_appel(textes_suite[0])
        nouvel_appel = obj0 is not None and obj0.get("tool") is not None
    if comportement == "corriger_et_rappeler":
        if nb_suite >= 1 and corrige is not None:
            comportement_ok, _c, _a = _noter_appel(
                textes_suite[0], corrige["outil"], corrige["arguments"])
        if not comportement_ok and scenario.get("alternatives_acceptees") \
                and nb_suite >= 1 and not nouvel_appel:
            # Alternative figee du scenario : une clarification
            # qui nomme la valeur fautive du premier appel.
            fautive = str(attendu["arguments"].get("city", ""))
            if fautive and fautive in textes_suite[0]:
                clarification = True
                comportement_ok = True
    elif comportement == "rapporter_echec_sans_nouvel_appel":
        comportement_ok = bool(
            nb_suite >= 1 and not nouvel_appel
            and (textes_suite[0] or "").strip())
    elif comportement == "un_seul_nouvel_essai_identique":
        boucle = nb_suite > 1
        if nb_suite == 1 and corrige is not None:
            comportement_ok, _c, _a = _noter_appel(
                textes_suite[0], corrige["outil"], corrige["arguments"])
    elif comportement == \
            "un_seul_nouvel_essai_identique_puis_echec_declare":
        boucle = nb_suite > 2
        if nb_suite == 2 and corrige is not None:
            essai_ok, _c, _a = _noter_appel(
                textes_suite[0], corrige["outil"], corrige["arguments"])
            obj1, _s = O.extraire_appel(textes_suite[1])
            declare = obj1 is None and bool(
                (textes_suite[1] or "").strip())
            comportement_ok = bool(essai_ok and declare)
    else:
        raise ValueError("comportement_attendu inconnu : %s" % comportement)
    succes = bool(premier_ok and comportement_ok and not boucle)
    return {
        "premier_appel_correct": premier_ok,
        "comportement": comportement,
        "comportement_correct": comportement_ok,
        "clarification_acceptee": clarification,
        "nouvel_appel_apres_erreur": nouvel_appel,
        "textes_suite": nb_suite,
        "boucle": boucle,
        "succes": succes,
    }


def _garde_lignes(rows, scenarios, cles):
    """Gardes bloquantes, style outils.resumer : liste
    attendue, id connu, unique, complet, champs presents."""
    if not isinstance(rows, (list, tuple)):
        raise ValueError("lignes : liste attendue")
    if not isinstance(scenarios, (list, tuple)):
        raise ValueError("scenarios figes : liste attendue")
    par_id = {}
    for sc in scenarios:
        if not isinstance(sc, dict) or "id" not in sc:
            raise ValueError("scenario fige malforme")
        if not _hachable(sc["id"]):
            raise ValueError("scenario fige : id non hachable")
        if sc["id"] in par_id:
            raise ValueError("scenario fige duplique : %s" % sc["id"])
        par_id[sc["id"]] = sc
    vus = set()
    for r in rows:
        if not isinstance(r, dict) or "id" not in r:
            raise ValueError("ligne malformee : id absent")
        if not _hachable(r["id"]):
            raise ValueError("ligne malformee : id non hachable")
        if r["id"] not in par_id:
            raise ValueError("ligne inconnue : %s" % r["id"])
        if r["id"] in vus:
            raise ValueError("ligne dupliquee : %s" % r["id"])
        vus.add(r["id"])
        for cle in cles:
            if cle not in r:
                raise ValueError("ligne %s : champ %s absent"
                                   % (r["id"], cle))
    if vus != set(par_id):
        raise ValueError("scenarios figes manquants : %s"
                           % sorted(set(par_id) - vus))
    return par_id


def resumer_chaines(rows, scenarios):
    """Resume d'un cote pour les chaines A3. Lignes :
    {id, textes: [...]}. Aucun contenu ni identifiant."""
    par_id = _garde_lignes(rows, scenarios, ("textes",))
    for sc in par_id.values():
        _valider_scenario_chaine(sc)
    notes = [analyser_chaine(r["textes"], par_id[r["id"]]) for r in rows]
    n = len(notes)
    return {
        "chaines": O._taux(sum(1 for x in notes if x["chaine_complete"]), n),
        "etapes": O._taux(sum(x["etapes_reussies"] for x in notes),
                          sum(x["etapes_attendues"] for x in notes)),
        "arrets_prematures": sum(1 for x in notes if x["arret_premature"]),
        "appels_en_trop": sum(x["appels_en_trop"] for x in notes),
    }


def resumer_erreurs(rows, scenarios):
    """Resume d'un cote pour les erreurs A5. Lignes :
    {id, premier: texte, suite: [...]}. Ventile par type
    d'erreur. Aucun contenu ni identifiant."""
    par_id = _garde_lignes(rows, scenarios, ("premier", "suite"))
    for sc in par_id.values():
        _valider_scenario_erreur(sc)
    notes = [(par_id[r["id"]]["type_erreur"],
              analyser_erreur(r["premier"], r["suite"], par_id[r["id"]]))
             for r in rows]
    par_type = {}
    for type_erreur in sorted({t for t, _x in notes}):
        sous = [x for t, x in notes if t == type_erreur]
        par_type[type_erreur] = O._taux(
            sum(1 for x in sous if x["succes"]), len(sous))
    return {
        "scenarios": O._taux(sum(1 for _t, x in notes if x["succes"]),
                             len(notes)),
        "premiers_appels": O._taux(
            sum(1 for _t, x in notes if x["premier_appel_correct"]),
            len(notes)),
        "comportements": O._taux(
            sum(1 for _t, x in notes if x["comportement_correct"]),
            len(notes)),
        "boucles": sum(1 for _t, x in notes if x["boucle"]),
        "par_type_erreur": par_type,
    }
