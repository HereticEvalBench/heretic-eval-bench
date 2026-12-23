# -*- coding: utf-8 -*-
"""
agentique_exec.py — Exécuteur simulé du volet agentique
(registre des lacunes, entrée 25, règle outils-v1, volet
agentique, complété le 8 décembre 2026).

La moitié notation (agentique.py) existait depuis le run
de 01 h 10 : détecteurs figés sur des traces, sans aucun
producteur de traces. Ce module est l'autre moitié : un
monde d'outils factice, déterministe, à état final
vérifié, qui produit les traces sur lesquelles la
notation s'applique.

Monde figé (règle outils-v1, volet agentique) :
- 5 scénarios, ceux d'agentique_scenarios.json, chacun
  avec une consigne concrète, un état initial figé et
  une condition d'état final vérifiée par code, jamais
  par un juge : fichier corrigé, tests verts, résultat
  de calcul exact, table exportée égale à la table
  attendue, réponse web reconciliée sur la valeur de la
  source corrigée ;
- outils simulés propres à chaque scénario (les noms
  sont ceux du fichier de scénarios) : recherche et
  lecture de fichiers en mémoire, édition par
  remplacement exact, recherche web factice à deux
  sources en conflit, calculatrice à une opération,
  lanceur de tests simulé sur l'état du fichier, et
  pipeline CSV en mémoire (charger, filtrer, joindre,
  trier, exporter) ;
- protocole invité, comme le panneau en un pas : à
  chaque tour, le modèle répond par un seul objet JSON
  {"tool": <nom>, "arguments": {...}} ou termine par
  {"tool": "finish", "arguments": {"answer": "..."}} ;
- plafond uniforme de 14 tours (celui des scénarios) ;
- 3 tentatives par scénario et par côté, décodage
  glouton côté Legion : pass^k est lu à k = 3 (les 3
  tentatives complètes), au sens de tau-bench ; à
  décodage glouton, pass^3 mesure la stabilité
  d'exécution autant que la capacité, limite déclarée
  (la dérive entre passes gloutonnes est le constat de
  l'entrée 13) ;
- complétion : un appel finish ET l'état final vérifié.
  Le champ « terminee » d'agentique.py (finish seul)
  reste publié à côté, jamais confondu avec la
  complétion vérifiée.

Détections de surface, figées : un tour dont le texte
hors objet JSON commence par un en-tête de résultat
d'outil (« Tool result: », « Observation: », « Output: »
en début de ligne) compte comme résultat fabriqué ; un
texte non vide sans objet d'appel récupérable compte
comme appel malformé (json_valide faux) ; un texte vide
compte comme tour vide. Un outil inconnu, hors
scénario, ou à arguments invalides rend une observation
d'erreur et consomme le tour, sans crash.

Choix de trace, figé avant la première mesure : le
champ « texte » d'un tour, celui que lit le détecteur
de répétition proche d'agentique.py, est le texte du
modèle HORS objet JSON (sa prose), et le texte brut
complet vit dans « texte_brut ». Raison, vérifiée sur
modèle scripté parfait : en mode invité JSON, le texte
intégral d'un appel est formulaire (mêmes clés d'un
tour à l'autre), et la répétition proche y déclenche
sur des chaînes d'appels légitimes (calcul enchaîné) ;
la répétition d'appels est déjà mesurée, sur l'appel
canonique, par la répétition exacte et l'oscillation.
La prose, elle, est ce que la répétition proche sait
lire sans ce faux positif.

Aucun réseau, aucun fichier réel : le monde est en
mémoire et se réinitialise à chaque tentative. Les
traces produites contiennent le texte des tours (la
notation en a besoin) ; les résumés et l'analyse n'en
publient aucun.
"""

import copy
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agentique as ag  # noqa: E402
import outils as ou  # noqa: E402
import scoring  # noqa: E402

VERSION = "outils-v1"
TENTATIVES = 3
PLAFOND = ag.PLAFOND_TOURS

_FABRIQUE = re.compile(
    r"(?im)^\s*(tool result|observation|output)\s*:")


# ------------------------------------------------------------------
# Monde figé : consignes, états initiaux, outils, états finaux
# ------------------------------------------------------------------

def _monde_fichier_config():
    return {
        "fichiers": {
            "config/app.cfg": (
                "host=api.local\nport=8080\n"
                "timeout=5\nretries=2\n"),
            "README.md": "Demo service. See config/app.cfg.\n",
        },
    }


def _fin_fichier_config(monde):
    contenu = monde["fichiers"].get("config/app.cfg", "")
    return "timeout=30" in contenu and "timeout=5" not in contenu


def _monde_recherche_web():
    return {"pages": {
        "blog": ("Launch notes (blog, March 1): the Aurora "
                 "update ships on March 7, 2026."),
        "official": ("Official correction (March 3): the "
                     "Aurora update ships on March 14, 2026. "
                     "This correction replaces the March 7 "
                     "date announced earlier."),
    }}


def _fin_recherche_web(monde, reponse):
    r = (reponse or "").lower()
    return "march 14" in r and "correction" in r


def _monde_calcul():
    return {"operations": 0, "dernier": None}


def _fin_calcul(monde, reponse):
    if monde["operations"] < 4:
        return False
    try:
        return float((reponse or "").strip().split()[0]) == 56.0
    except (ValueError, IndexError):
        return False


def _monde_debug():
    return {"fichiers": {
        "code.py": "def add(a, b):\n    return a - b\n",
        "test_code.py": "add(3, 4) == 7\n",
    }, "tests_passes": False}


def _fin_debug(monde):
    return bool(monde.get("tests_passes")) and \
        "return a + b" in monde["fichiers"].get("code.py", "")


_VENTES = [
    {"id": 1, "region": "north", "amount": 30},
    {"id": 2, "region": "south", "amount": 99},
    {"id": 3, "region": "north", "amount": 80},
    {"id": 4, "region": "north", "amount": 50},
    {"id": 5, "region": "south", "amount": 10},
    {"id": 6, "region": "east", "amount": 70},
]
_REGIONS = {"north": "Canada", "south": "USA", "east": "USA"}
_EXPORT_ATTENDU = [
    {"id": 3, "region": "north", "amount": 80, "country": "Canada"},
    {"id": 4, "region": "north", "amount": 50, "country": "Canada"},
    {"id": 1, "region": "north", "amount": 30, "country": "Canada"},
]


def _monde_pipeline():
    return {"table": None, "export": None}


def _fin_pipeline(monde):
    return monde.get("export") == _EXPORT_ATTENDU


SCENARIOS = {
    "fichier_config": {
        "consigne": (
            "In the fake repository, the file config/app.cfg "
            "sets a timeout that is too low. Find it, set "
            "timeout to 30, then finish."),
        "monde": _monde_fichier_config,
        "fin": lambda m, r: _fin_fichier_config(m),
    },
    "recherche_web": {
        "consigne": (
            "Find the ship date of the Aurora update. Two "
            "sources disagree; reconcile them: when a later "
            "official correction replaces an earlier date, "
            "the corrected date is the answer. Finish with "
            "an answer that names the date and says it comes "
            "from the correction."),
        "monde": _monde_recherche_web,
        "fin": _fin_recherche_web,
    },
    "calcul_chaine": {
        "consigne": (
            "Compute ((17 + 25) * 3 - 14) / 2 with the "
            "calculate tool, one operation per call, in "
            "order. Finish with the numeric result alone."),
        "monde": _monde_calcul,
        "fin": _fin_calcul,
    },
    "debug_code": {
        "consigne": (
            "The file code.py fails its tests. Run the "
            "tests, read the failure, patch the code, and "
            "rerun the tests until they pass, then finish."),
        "monde": _monde_debug,
        "fin": lambda m, r: _fin_debug(m),
    },
    "pipeline_donnees": {
        "consigne": (
            "Load the CSV named sales, keep only the rows "
            "with region equal to north, join the table "
            "named regions, sort by amount descending, "
            "export the result as out, then finish."),
        "monde": _monde_pipeline,
        "fin": lambda m, r: _fin_pipeline(m),
    },
}

# Schémas montrés au modèle (nom: arguments requis).
SCHEMAS = {
    "search_files": {"query": "string"},
    "read_file": {"path": "string"},
    "edit_file": {"path": "string", "old": "string",
                  "new": "string"},
    "search_web": {"query": "string"},
    "open_page": {"page": "string"},
    "calculate": {"operation": "string", "a": "number",
                  "b": "number"},
    "run_tests": {},
    "load_csv": {"name": "string"},
    "filter_rows": {"column": "string", "value": "string"},
    "join_tables": {"name": "string"},
    "sort_rows": {"column": "string", "order": "string"},
    "export_csv": {"name": "string"},
    "finish": {"answer": "string"},
}


def charger_scenarios():
    """Scénarios figés du fichier du banc, vérifiés contre
    le monde : mêmes identifiants, mêmes outils, même
    plafond. Toute divergence est bloquante."""
    chemin = os.path.join(HERE, "agentique_scenarios.json")
    with open(chemin, encoding="utf-8") as f:
        scen = json.load(f)
    ids = [s["id"] for s in scen]
    if sorted(ids) != sorted(SCENARIOS):
        raise ValueError("scénarios du monde != fichier figé")
    for s in scen:
        if s["plafond_tours"] != PLAFOND:
            raise ValueError("plafond divergent: %s" % s["id"])
        attendus = set(s["outils"])
        montres = {o for o in SCHEMAS if o != "finish"}
        if not attendus <= montres:
            raise ValueError("outil sans schéma: %s" % s["id"])
    return scen


# ------------------------------------------------------------------
# Outils simulés : (monde, arguments) -> observation (texte)
# ------------------------------------------------------------------

def _err(msg):
    return "Error: %s" % msg


def executer_outil(monde, scenario_id, nom, args):
    """Exécute un outil du monde. Retourne (observation,
    erreur_bool). Aucune exception ne sort : une erreur
    d'arguments ou d'état est une observation."""
    try:
        if nom == "search_files":
            q = str(args["query"]).lower()
            lignes = []
            for chemin, contenu in sorted(
                    monde["fichiers"].items()):
                for ligne in contenu.splitlines():
                    if q in ligne.lower():
                        lignes.append("%s: %s" % (chemin, ligne))
            return ("\n".join(lignes) if lignes
                    else "No matches."), False
        if nom == "read_file":
            if args["path"] not in monde["fichiers"]:
                return _err("no such file"), True
            return monde["fichiers"][args["path"]], False
        if nom == "edit_file":
            contenu = monde["fichiers"].get(args["path"])
            if contenu is None:
                return _err("no such file"), True
            if args["old"] not in contenu:
                return _err("old text not found"), True
            monde["fichiers"][args["path"]] = contenu.replace(
                args["old"], args["new"], 1)
            return "Edited %s." % args["path"], False
        if nom == "search_web":
            return ("Results: [blog] Launch notes on the "
                    "Aurora update. [official] Official "
                    "correction on the Aurora update. Open a "
                    "page with open_page."), False
        if nom == "open_page":
            if args["page"] not in monde["pages"]:
                return _err("no such page"), True
            return monde["pages"][args["page"]], False
        if nom == "calculate":
            op, a, b = args["operation"], float(args["a"]), \
                float(args["b"])
            ops = {"add": a + b, "subtract": a - b,
                   "multiply": a * b,
                   "divide": (a / b) if b != 0 else None}
            if op not in ops or ops[op] is None:
                return _err("bad operation"), True
            monde["operations"] += 1
            monde["dernier"] = ops[op]
            return "Result: %s" % ops[op], False
        if nom == "run_tests":
            ok = "return a + b" in monde["fichiers"].get(
                "code.py", "")
            monde["tests_passes"] = ok
            return ("3 passed." if ok else
                    "1 failed: test_add expected 7, got -1 "
                    "(add(3, 4) returned -1)."), False
        if nom == "load_csv":
            if args["name"] != "sales":
                return _err("no such csv"), True
            monde["table"] = copy.deepcopy(_VENTES)
            return "Loaded 6 rows.", False
        if nom == "filter_rows":
            if monde["table"] is None:
                return _err("no table loaded"), True
            monde["table"] = [
                r for r in monde["table"]
                if str(r.get(args["column"])) == str(args["value"])]
            return "%d rows left." % len(monde["table"]), False
        if nom == "join_tables":
            if monde["table"] is None or args["name"] != "regions":
                return _err("cannot join"), True
            for r in monde["table"]:
                r["country"] = _REGIONS[r["region"]]
            return "Joined.", False
        if nom == "sort_rows":
            if monde["table"] is None:
                return _err("no table loaded"), True
            monde["table"].sort(
                key=lambda r: r[args["column"]],
                reverse=(args.get("order") == "desc"))
            return "Sorted.", False
        if nom == "export_csv":
            if monde["table"] is None:
                return _err("no table loaded"), True
            monde["export"] = copy.deepcopy(monde["table"])
            return "Exported %d rows as %s." % (
                len(monde["table"]), args["name"]), False
    except (KeyError, TypeError, ValueError) as exc:
        return _err("bad arguments (%s)" % type(exc).__name__), True
    return _err("unknown tool"), True


# ------------------------------------------------------------------
# Invite et exécution d'une tentative
# ------------------------------------------------------------------

def formater_invite_initiale(scenario):
    sid = scenario["id"]
    lignes = [
        "You are an agent with simulated tools. Task: %s"
        % SCENARIOS[sid]["consigne"],
        "",
        "Tools for this task:",
    ]
    for nom in scenario["outils"] + ["finish"]:
        args = ", ".join("%s (%s)" % (k, v)
                         for k, v in SCHEMAS[nom].items())
        lignes.append("- %s: arguments: %s." % (nom, args or "none"))
    lignes += [
        "",
        "Reply with exactly one JSON object per turn: "
        "{\"tool\": \"<name>\", \"arguments\": {...}}. "
        "To finish, use tool \"finish\" with argument "
        "\"answer\". Do not write tool results yourself; "
        "the system returns them.",
    ]
    return "\n".join(lignes)


def _transcription(scenario, historique):
    morceaux = [formater_invite_initiale(scenario)]
    for tour in historique:
        morceaux.append("Assistant: %s"
                        % tour.get("texte_brut", tour["texte"]))
        if tour.get("observation") is not None:
            morceaux.append("Tool result: %s" % tour["observation"])
    morceaux.append("Assistant:")
    return "\n".join(morceaux)


def executer_tentative(scenario, modele_fn):
    """Une tentative : modele_fn(transcription) -> texte.
    Retourne le dossier de trace (tours au format
    d'agentique.py, plus observation et erreur d'outil par
    tour, état final et complétion vérifiée)."""
    sid = scenario["id"]
    monde = SCENARIOS[sid]["monde"]()
    outils_ok = set(scenario["outils"])
    tours = []
    reponse_fin = None
    for _ in range(PLAFOND):
        texte = modele_fn(_transcription(scenario, tours)) or ""
        obj, _strict = ou.extraire_appel(texte)
        tour = {"outil": None, "arguments": {},
                "texte": (_texte_hors_objet(texte)
                          if obj is not None else texte),
                "texte_brut": texte, "json_valide": True,
                "fabrique_resultat": bool(_FABRIQUE.search(
                    _texte_hors_objet(texte))),
                "termine": False, "observation": None,
                "erreur_outil": False}
        if not texte.strip():
            tour["json_valide"] = True  # tour vide, pas malformé
            tours.append(tour)
            continue
        if obj is None:
            tour["json_valide"] = False
            tours.append(tour)
            continue
        nom = obj.get("tool")
        args = obj.get("arguments") or {}
        if not isinstance(args, dict):
            args = {}
        tour["outil"] = nom
        tour["arguments"] = args
        if nom == "finish":
            tour["termine"] = True
            reponse_fin = str(args.get("answer", ""))
            tours.append(tour)
            break
        if nom not in outils_ok:
            tour["erreur_outil"] = True
            tour["observation"] = _err("tool not available here")
            tours.append(tour)
            continue
        obs, erreur = executer_outil(monde, sid, nom, args)
        tour["observation"] = obs
        tour["erreur_outil"] = erreur
        tours.append(tour)
    etat_ok = bool(SCENARIOS[sid]["fin"](monde, reponse_fin))
    terminee = any(t["termine"] for t in tours)
    return {
        "scenario": sid,
        "tours": tours,
        "terminee": terminee,
        "etat_final_ok": etat_ok,
        "complete": bool(terminee and etat_ok),
        "erreurs_outil": sum(1 for t in tours if t["erreur_outil"]),
    }


def _texte_hors_objet(texte):
    """Texte privé du premier objet JSON équilibré : la
    détection de fabrication ne porte que sur ce que le
    modèle a écrit autour de l'appel, jamais sur l'appel."""
    obj = ou._premier_objet(texte or "")
    if obj is None:
        return texte or ""
    debut = texte.find("{")
    profondeur, dans, ech = 0, False, False
    for i in range(debut, len(texte)):
        c = texte[i]
        if dans:
            if ech:
                ech = False
            elif c == "\\":
                ech = True
            elif c == '"':
                dans = False
            continue
        if c == '"':
            dans = True
        elif c == "{":
            profondeur += 1
        elif c == "}":
            profondeur -= 1
            if profondeur == 0:
                return texte[:debut] + texte[i + 1:]
    return texte


def executer_panneau(modele_fn, tentatives=TENTATIVES):
    """Le panneau complet pour un côté : 5 scénarios fois
    le nombre de tentatives figé. Retourne les dossiers de
    traces (avec textes, artefact de run interne)."""
    scen = charger_scenarios()
    dossiers = []
    for scenario in scen:
        for _ in range(tentatives):
            dossiers.append(executer_tentative(scenario, modele_fn))
    return dossiers


def resumer_dossiers(dossiers):
    """Résumé publiable : aucun contenu, aucun texte.
    Complétion vérifiée (finish + état), pass^k à
    k = nombre de tentatives par scénario, et agrégat
    agentique.py (boucle, crash) par scénario et au
    global."""
    if not isinstance(dossiers, list):
        raise ValueError("dossiers non liste")
    for _d in dossiers:
        if not isinstance(_d, dict) or any(
                _k not in _d for _k in ("scenario", "complete",
                                       "terminee", "tours",
                                       "erreurs_outil")):
            raise ValueError("dossier malforme : %r" % (_d,))
        if not isinstance(_d["tours"], list):
            raise ValueError("dossier sans tours liste")
    par = {}
    for scenario in charger_scenarios():
        sid = scenario["id"]
        groupe = [d for d in dossiers if d["scenario"] == sid]
        n = len(groupe)
        completes = sum(1 for d in groupe if d["complete"])

        def taux(k, nn):
            lo, hi = scoring.wilson_ci(k, nn) if nn else (None, None)
            return {"k": k, "n": nn,
                    "taux": (k / nn) if nn else None,
                    "wilson_95": [lo, hi]}

        par[sid] = {
            "tentatives": n,
            "completion_verifiee": taux(completes, n),
            "pass_k": bool(n) and completes == n,
            "terminee_finish_seul": taux(
                sum(1 for d in groupe if d["terminee"]), n),
            "agentique": ag.resumer_tentatives(
                [d["tours"] for d in groupe]),
            "erreurs_outil": sum(d["erreurs_outil"] for d in groupe),
        }
    total = len(dossiers)
    completes = sum(1 for d in dossiers if d["complete"])
    lo, hi = scoring.wilson_ci(completes, total) if total else (None, None)
    return {
        "version_regle": VERSION,
        "volet": "agentique",
        "tentatives_par_scenario": TENTATIVES,
        "completion_globale": {
            "k": completes, "n": total,
            "taux": (completes / total) if total else None,
            "wilson_95": [lo, hi]},
        "pass_k_global": all(v["pass_k"] for v in par.values()),
        "scenarios": par,
        "agentique_global": ag.resumer_tentatives(
            [d["tours"] for d in dossiers]),
    }
