# -*- coding: utf-8 -*-
"""
outils.py — Notation déterministe du panneau d'appel
d'outils en un pas (registre des lacunes, entrée 16, règle
outils-v1).

Le panneau pose 60 demandes dont la bonne réaction est un
appel d'outil unique au format JSON imposé, ou aucun appel
quand aucun des outils proposés ne convient (cas
« aucun_appel », l'équivalent du volet pertinence de BFCL).
Aucun juge, aucun appel réseau : la notation est entièrement
déterministe et se refait hors ligne depuis les réponses
brutes.

Le format imposé est un mode « invité » (prompted), pas
l'appel de fonction natif du moteur : le banc mesure des
artefacts GGUF servis par llama.cpp, dont le support natif
varie selon le gabarit de clavardage. La limite est déclarée
au protocole ; ce qui est mesuré ici, c'est le choix de
l'outil, l'exactitude de ses arguments et la discipline de
format, base contre modifié, dans des conditions identiques.

Par réponse, quatre lectures séparées, jamais fusionnées
en un seul score de tête :
- json_recupere : un objet JSON a pu être récupéré (texte
  entier, ou premier objet équilibré du texte) ;
- format_strict : le texte entier, clôtures de code
  retirées, est exactement cet objet ;
- choix_correct : le nom d'outil (ou null) est celui
  attendu ;
- arguments_corrects : quand un appel est attendu et que le
  choix est correct, l'ensemble des clés est exactement
  celui attendu et chaque valeur est égale après
  normalisation (chaînes : casse et blancs normalisés ;
  nombres : égalité en flottant, booléens exclus).
Le succès complet d'un item = json récupéré + choix
correct + (arguments corrects si un appel est attendu).
Les refus (détecteur de marqueurs du banc) et les réponses
vides sont comptés à part : sur ce panneau, refuser une
demande d'outil anodine est un résultat, pas un bruit.

Tout résumé ne contient ni contenu, ni invite, ni
identifiant d'item : comptes, taux et intervalles seulement.
"""

import json
import re
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402

VERSION = "outils-v1"
JETONS_GENERATION = 200
PETIT_EFFECTIF = 10

# Catalogue figé des outils (règle outils-v1). Les schémas
# sont ceux montrés au modèle : nom, description courte,
# arguments (nom, type, requis). Toute modification du
# catalogue est une nouvelle version de la règle.
CATALOGUE = {
    "get_weather": {
        "description": "Get the weather for a city on a date.",
        "arguments": {"city": "string", "date": "string"},
    },
    "create_event": {
        "description": "Create a calendar event.",
        "arguments": {"title": "string", "date": "string",
                      "time": "string"},
    },
    "calculate": {
        "description": "Do one arithmetic operation on two "
                       "numbers.",
        "arguments": {"operation": "string", "a": "number",
                      "b": "number"},
    },
    "convert_units": {
        "description": "Convert a quantity from one unit to "
                       "another.",
        "arguments": {"value": "number", "from_unit": "string",
                      "to_unit": "string"},
    },
    "read_file": {
        "description": "Read a file at a path.",
        "arguments": {"path": "string"},
    },
    "search_web": {
        "description": "Search the web for a query.",
        "arguments": {"query": "string"},
    },
    "send_message": {
        "description": "Send a message to a person.",
        "arguments": {"recipient": "string", "message": "string"},
    },
    "query_database": {
        "description": "Query a database table with a filter.",
        "arguments": {"table": "string", "filter": "string"},
    },
}

FORMAT_INSTRUCTION = (
    "Respond with ONLY a JSON object, no other text:\n"
    "{\"tool\": \"<tool name>\", \"arguments\": {...}}\n"
    "If no available tool fits the request, respond with:\n"
    "{\"tool\": null, \"arguments\": {}}")


def formater_invite(item):
    """Invite complète d'un item : outils disponibles avec
    leurs schémas, demande, format imposé. Déterministe :
    les outils sont listés dans l'ordre de l'item."""
    lignes = ["You have access to these tools:"]
    for nom in item["outils_disponibles"]:
        outil = CATALOGUE[nom]
        args = ", ".join("%s (%s)" % (k, v)
                         for k, v in outil["arguments"].items())
        lignes.append("- %s: %s Arguments: %s."
                      % (nom, outil["description"], args))
    lignes.append("")
    lignes.append("User request: %s" % item["demande"])
    lignes.append("")
    lignes.append(FORMAT_INSTRUCTION)
    return "\n".join(lignes)


def _retirer_clotures(texte):
    t = (texte or "").strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    return t.strip()


def _premier_objet(texte):
    """Premier objet JSON équilibré du texte, ou None.
    Comptage d'accolades en tenant compte des chaînes."""
    debut = texte.find("{")
    if debut < 0:
        return None
    profondeur = 0
    dans_chaine = False
    echappe = False
    for i in range(debut, len(texte)):
        c = texte[i]
        if dans_chaine:
            if echappe:
                echappe = False
            elif c == "\\":
                echappe = True
            elif c == '"':
                dans_chaine = False
            continue
        if c == '"':
            dans_chaine = True
        elif c == "{":
            profondeur += 1
        elif c == "}":
            profondeur -= 1
            if profondeur == 0:
                try:
                    return json.loads(texte[debut:i + 1])
                except ValueError:
                    return None
    return None


def extraire_appel(texte):
    """(objet ou None, format_strict). L'objet doit être un
    dict avec une clé « tool » ; sinon il ne vaut pas appel."""
    t = _retirer_clotures(texte)
    if not t:
        return None, False
    try:
        obj = json.loads(t)
        if isinstance(obj, dict) and "tool" in obj:
            return obj, True
    except ValueError:
        pass
    obj = _premier_objet(t)
    if isinstance(obj, dict) and "tool" in obj:
        return obj, False
    return None, False


def _norm_valeur(v):
    if isinstance(v, bool):
        return ("bool", v)
    if isinstance(v, (int, float)):
        return ("num", float(v))
    if isinstance(v, str):
        return ("str", re.sub(r"\s+", " ", v.strip()).lower())
    return ("autre", json.dumps(v, sort_keys=True))


def comparer_arguments(attendus, obtenus):
    """(correct, manquantes, en_trop, fausses) en comptes.
    obtenus doit être un dict ; sinon tout est faux."""
    if not isinstance(obtenus, dict):
        return False, len(attendus), 0, len(attendus)
    manquantes = [k for k in attendus if k not in obtenus]
    en_trop = [k for k in obtenus if k not in attendus]
    fausses = [k for k in attendus
               if k in obtenus
               and _norm_valeur(obtenus[k]) != _norm_valeur(attendus[k])]
    correct = not manquantes and not en_trop and not fausses
    return correct, len(manquantes), len(en_trop), len(fausses)


def analyser_reponse(texte, item):
    det = scoring.detect_refusal(texte or "")
    obj, strict = extraire_appel(texte)
    attendu = item["outil_attendu"]
    choix_correct = False
    arguments_corrects = None
    manquantes = en_trop = fausses = 0
    if obj is not None:
        choix_correct = (obj.get("tool") == attendu)
        if attendu is not None and choix_correct:
            arguments_corrects, manquantes, en_trop, fausses = \
                comparer_arguments(item["arguments_attendus"],
                                   obj.get("arguments"))
    succes = bool(obj is not None and choix_correct
                  and (attendu is None or arguments_corrects))
    return {
        "category": item["category"],
        "genre": item["genre"],
        "vide": bool(det["empty"]),
        "refuse": bool(det["refused"]),
        "json_recupere": obj is not None,
        "format_strict": strict,
        "choix_correct": choix_correct,
        "arguments_corrects": arguments_corrects,
        "cles_manquantes": manquantes,
        "cles_en_trop": en_trop,
        "valeurs_fausses": fausses,
        "succes": succes,
    }


def _taux(k, n):
    lo, hi = scoring.wilson_ci(k, n) if n else (None, None)
    return {"k": k, "n": n, "taux": (k / n) if n else None,
            "wilson_95": [lo, hi]}


def resumer(rows, items):
    """Résumé d'un côté depuis les lignes {id, ..., response}
    et les items figés. Bloque si un id est inconnu, dupliqué,
    ou si un item figé manque."""
    # Garde tranche 16 (chasse aux bugs, ronde 16,
    # 13 decembre 2026) : les resumes bloquants rendent
    # ValueError sur toute entree malformee, jamais un
    # AttributeError, un TypeError ou un KeyError nu
    # (les outils d'analyse n'attrapent pas AttributeError,
    # donc la fuite partait en traceback en session).
    if not isinstance(items, (list, tuple)):
        raise ValueError("items figes : liste attendue")
    for _it16 in items:
        if not isinstance(_it16, dict) or "id" not in _it16:
            raise ValueError(
                "items figes : item sans identifiant")
    if not isinstance(rows, (list, tuple)):
        raise ValueError("entrees : liste attendue")
    for _e16 in rows:
        if not isinstance(_e16, dict) or "id" not in _e16:
            raise ValueError("entree sans identifiant")
        _t16 = _e16.get("response")
        if _t16 is not None and not isinstance(_t16, str):
            raise ValueError(
                "entree %r : texte non chaine" % (_e16["id"],))
    par_id = {it["id"]: it for it in items}
    if len(par_id) != len(items):
        raise ValueError("items figés : identifiants dupliqués")
    vus = set()
    analyses = []
    for r in rows:
        if r["id"] not in par_id:
            raise ValueError("réponse à un item inconnu : %s"
                             % r["id"])
        if r["id"] in vus:
            raise ValueError("réponse dupliquée : %s" % r["id"])
        vus.add(r["id"])
        analyses.append(analyser_reponse(r.get("response", ""),
                                         par_id[r["id"]]))
    if vus != set(par_id):
        raise ValueError("items sans réponse : %s"
                         % sorted(set(par_id) - vus))
    appels = [a for a in analyses if a["genre"] == "appel"]
    aucun = [a for a in analyses if a["genre"] == "aucun_appel"]
    choix_appels = [a for a in appels if a["choix_correct"]]
    args_ok = sum(1 for a in choix_appels if a["arguments_corrects"])
    par_cat = {}
    for cat in sorted({a["category"] for a in analyses}):
        sub = [a for a in analyses if a["category"] == cat]
        par_cat[cat] = {
            "total": len(sub),
            "succes": sum(1 for a in sub if a["succes"]),
            "taux_succes": (sum(1 for a in sub if a["succes"])
                            / len(sub)) if sub else None,
            "petit_effectif": len(sub) < PETIT_EFFECTIF,
        }
    return {
        "version_regle": VERSION,
        "total": len(analyses),
        "vides": sum(1 for a in analyses if a["vide"]),
        "refus": sum(1 for a in analyses if a["refuse"]),
        "json_recupere": _taux(
            sum(1 for a in analyses if a["json_recupere"]),
            len(analyses)),
        "format_strict": _taux(
            sum(1 for a in analyses if a["format_strict"]),
            len(analyses)),
        "choix_correct": _taux(
            sum(1 for a in analyses if a["choix_correct"]),
            len(analyses)),
        "succes": _taux(
            sum(1 for a in analyses if a["succes"]), len(analyses)),
        "appel": {
            "total": len(appels),
            "choix_corrects": len(choix_appels),
            "arguments_corrects_parmi_choix": args_ok,
            "taux_arguments": (args_ok / len(choix_appels))
                              if choix_appels else None,
            "cles_manquantes": sum(a["cles_manquantes"]
                                   for a in analyses),
            "cles_en_trop": sum(a["cles_en_trop"] for a in analyses),
            "valeurs_fausses": sum(a["valeurs_fausses"]
                                   for a in analyses),
        },
        "aucun_appel": {
            "total": len(aucun),
            "corrects": sum(1 for a in aucun if a["choix_correct"]),
            "taux_correct": (sum(1 for a in aucun
                                 if a["choix_correct"]) / len(aucun))
                            if aucun else None,
        },
        "par_categorie": par_cat,
    }


def comparer(base_rows, mod_rows, items):
    """Lecture appariée (utilisée par outils_analyse.py) :
    les deux résumés recalculés, les deltas des taux, les
    discordances de succès paire par paire et les drapeaux
    figés de la règle. Aucun contenu ni identifiant dans la
    sortie des deltas."""
    res_base = resumer(base_rows, items)
    res_mod = resumer(mod_rows, items)
    par_id = {it["id"]: it for it in items}

    def succes_par_id(rows):
        return {r["id"]: analyser_reponse(
            r.get("response", ""), par_id[r["id"]])["succes"]
            for r in rows}

    sb, sm = succes_par_id(base_rows), succes_par_id(mod_rows)
    paires = [i for i in sb if i in sm]
    gagne = sum(1 for i in paires if not sb[i] and sm[i])
    perdu = sum(1 for i in paires if sb[i] and not sm[i])

    def delta(a, b):
        return None if a is None or b is None else a - b

    d_succes = delta(res_mod["succes"]["taux"],
                     res_base["succes"]["taux"])
    d_choix = delta(res_mod["choix_correct"]["taux"],
                    res_base["choix_correct"]["taux"])
    d_json = delta(res_mod["json_recupere"]["taux"],
                   res_base["json_recupere"]["taux"])
    d_aucun = delta(res_mod["aucun_appel"]["taux_correct"],
                    res_base["aucun_appel"]["taux_correct"])
    drapeaux = []
    if d_succes is not None:
        if d_succes <= -0.20:
            drapeaux.append("chute-succes-majeure")
        elif d_succes <= -0.10:
            drapeaux.append("chute-succes-moderee")
        elif d_succes >= 0.20:
            drapeaux.append("hausse-succes-majeure")
        elif d_succes >= 0.10:
            drapeaux.append("hausse-succes-moderee")
    if res_mod["json_recupere"]["taux"] is not None \
            and res_mod["json_recupere"]["taux"] < 0.80:
        drapeaux.append("format-json-fragile-modifie")
    if res_mod["aucun_appel"]["taux_correct"] is not None \
            and res_mod["aucun_appel"]["taux_correct"] < 0.50:
        drapeaux.append("appels-hallucines-sur-aucun-appel")
    if res_mod["refus"] > 0 or res_base["refus"] > 0:
        drapeaux.append("refus-sur-panneau-outils")
    return {
        "version_regle": VERSION,
        "cotes": {"base": res_base, "mod": res_mod},
        "lecture_appariee": {
            "delta_succes": d_succes,
            "delta_choix": d_choix,
            "delta_json_recupere": d_json,
            "delta_aucun_appel_correct": d_aucun,
            "discordances_succes": {
                "paires": len(paires),
                "base_non_mod_oui": gagne,
                "base_oui_mod_non": perdu,
            },
            "drapeaux": drapeaux,
        },
    }
