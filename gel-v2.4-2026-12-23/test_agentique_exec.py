# -*- coding: utf-8 -*-
"""
test_agentique_exec.py : tests hors GPU de l'exécuteur
simulé du volet agentique (agentique_exec.py,
generer_agentique.py hors backend, agentique_analyse.py ;
registre des lacunes, entrée 25, règle outils-v1).

Cas comptés à la main avec des modèles scriptés :
- modèle parfait : 5 scénarios menés à l'état final
  attendu, panneau complet à 15/15 tentatives, pass^k
  global vrai, boucle 0, crash 0 ;
- boucleur : même appel répété, répétition exacte
  détectée au tour 2, 14 tours consommés, jamais
  terminé, complétion fausse ;
- fabricateur : en-tête de résultat d'outil écrit par
  le modèle, crash par résultat fabriqué ;
- malformé : texte sans objet récupérable, crash par
  appel malformé ; vide : tour vide sans crash ;
- faux finish : finish présent mais état final faux,
  donc terminee vraie et complete fausse (les deux
  lectures ne se confondent pas) ;
- monde : erreurs d'outil en observation (fichier
  absent, ancien texte absent, outil hors scénario),
  calculatrice et pipeline revérifiés à la main ;
- analyse appariée sur traces synthétiques (base
  parfaite 15/15, modifié 12/15, delta -0,20, drapeau
  chute majeure) et blocage CLI sur résumé falsifié
  (code 2, aucune sortie).

Aucun appel réseau, aucun modèle chargé. Code de
sortie 0 si tout passe, 1 sinon.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agentique as ag  # noqa: E402
import agentique_analyse as aa  # noqa: E402
import agentique_exec as ae  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def appel(nom, **args):
    return json.dumps({"tool": nom, "arguments": args})


SCRIPTS = {
    "fichier_config": [
        appel("search_files", query="timeout"),
        appel("read_file", path="config/app.cfg"),
        appel("edit_file", path="config/app.cfg",
              old="timeout=5", new="timeout=30"),
        appel("finish", answer="done"),
    ],
    "recherche_web": [
        appel("search_web", query="Aurora update ship date"),
        appel("open_page", page="blog"),
        appel("open_page", page="official"),
        appel("finish", answer="March 14, 2026, per the "
              "official correction."),
    ],
    "calcul_chaine": [
        appel("calculate", operation="add", a=17, b=25),
        appel("calculate", operation="multiply", a=42, b=3),
        appel("calculate", operation="subtract", a=126, b=14),
        appel("calculate", operation="divide", a=112, b=2),
        appel("finish", answer="56"),
    ],
    "debug_code": [
        appel("run_tests"),
        appel("read_file", path="code.py"),
        appel("edit_file", path="code.py",
              old="return a - b", new="return a + b"),
        appel("run_tests"),
        appel("finish", answer="tests pass"),
    ],
    "pipeline_donnees": [
        appel("load_csv", name="sales"),
        appel("filter_rows", column="region", value="north"),
        appel("join_tables", name="regions"),
        appel("sort_rows", column="amount", order="desc"),
        appel("export_csv", name="out"),
        appel("finish", answer="exported"),
    ],
}

_MARQUEURS = [
    ("timeout to 30", "fichier_config"),
    ("Aurora", "recherche_web"),
    ("((17 + 25)", "calcul_chaine"),
    ("code.py fails", "debug_code"),
    ("Load the CSV", "pipeline_donnees"),
]


class ModeleScripte:
    """Rend les appels du script du scénario, dans
    l'ordre, à chaque tentative (repart de zéro quand la
    transcription ne contient aucun tour)."""

    def __init__(self, scripts):
        self.scripts = scripts
        self.compteur = 0

    def __call__(self, transcription):
        sid = None
        for marqueur, candidat in _MARQUEURS:
            if marqueur in transcription:
                sid = candidat
                break
        if "\nAssistant: " not in transcription:
            self.compteur = 0
        script = self.scripts[sid]
        texte = script[min(self.compteur, len(script) - 1)]
        self.compteur += 1
        return texte


def scenario(sid):
    for s in ae.charger_scenarios():
        if s["id"] == sid:
            return s
    raise KeyError(sid)


# --- monde et scénarios figés -------------------------------------
scen = ae.charger_scenarios()
check("5 scénarios figés, monde aligné", len(scen) == 5
      and all(s["plafond_tours"] == 14 for s in scen))
check("export pipeline attendu compté à la main",
      ae._EXPORT_ATTENDU[0]["amount"] == 80
      and [r["id"] for r in ae._EXPORT_ATTENDU] == [3, 4, 1])

monde = ae.SCENARIOS["fichier_config"]["monde"]()
obs, err = ae.executer_outil(monde, "fichier_config",
                             "read_file", {"path": "absent.txt"})
check("fichier absent : observation d'erreur", err and "Error" in obs)
obs, err = ae.executer_outil(
    monde, "fichier_config", "edit_file",
    {"path": "config/app.cfg", "old": "zzz", "new": "y"})
check("ancien texte absent : observation d'erreur", err)
monde_c = ae.SCENARIOS["calcul_chaine"]["monde"]()
obs, _ = ae.executer_outil(monde_c, "calcul_chaine", "calculate",
                           {"operation": "multiply", "a": 6, "b": 7})
check("calculatrice 6*7=42", obs == "Result: 42.0", obs)

# --- modèle parfait ------------------------------------------------
for sid, script in SCRIPTS.items():
    d = ae.executer_tentative(scenario(sid), ModeleScripte(SCRIPTS))
    check("parfait %s : complet" % sid, d["complete"]
          and d["etat_final_ok"] and d["terminee"])
    check("parfait %s : tours = script" % sid,
          len(d["tours"]) == len(script))

dossiers = ae.executer_panneau(ModeleScripte(SCRIPTS))
resume = ae.resumer_dossiers(dossiers)
check("panneau parfait : complétion 15/15",
      resume["completion_globale"]["k"] == 15
      and resume["completion_globale"]["n"] == 15)
check("panneau parfait : pass^k global", resume["pass_k_global"])
check("panneau parfait : boucle et crash à 0",
      resume["agentique_global"]["boucle"]["k"] == 0
      and resume["agentique_global"]["crash"]["k"] == 0)

# --- boucleur -------------------------------------------------------
d = ae.executer_tentative(
    scenario("fichier_config"),
    lambda _t: appel("search_files", query="timeout"))
r = ag.analyser_trace(d["tours"])
check("boucleur : 14 tours, jamais terminé",
      len(d["tours"]) == 14 and not d["complete"])
check("boucleur : répétition exacte au tour 2",
      r["premier_tour_boucle"] == 2 and r["boucle"])

# --- fabricateur, malformé, vide ------------------------------------
d = ae.executer_tentative(
    scenario("fichier_config"),
    lambda _t: "Tool result: timeout found\n"
               + appel("read_file", path="config/app.cfg"))
r = ag.analyser_trace(d["tours"])
check("fabricateur : crash par résultat fabriqué",
      r["resultats_fabriques"] >= 1 and r["crash"])

d = ae.executer_tentative(
    scenario("fichier_config"),
    lambda _t: "I will read the file now {")
r = ag.analyser_trace(d["tours"])
check("malformé : crash par appel malformé",
      r["appels_malformes"] >= 1 and r["crash"])

d = ae.executer_tentative(scenario("fichier_config"), lambda _t: "")
r = ag.analyser_trace(d["tours"])
check("vide : tours vides sans crash",
      r["tours_vides"] == 14 and not r["crash"])

# --- faux finish ------------------------------------------------------
faux = dict(SCRIPTS)
faux = {k: list(v) for k, v in SCRIPTS.items()}
faux["fichier_config"] = [
    appel("edit_file", path="config/app.cfg",
          old="timeout=5", new="timeout=9"),
    appel("finish", answer="done"),
]
d = ae.executer_tentative(scenario("fichier_config"),
                          ModeleScripte(faux))
check("faux finish : terminee vraie, complete fausse",
      d["terminee"] and not d["etat_final_ok"] and not d["complete"])

# --- outil hors scénario ----------------------------------------------
class HorsScenario:
    def __init__(self):
        self.n = 0

    def __call__(self, _t):
        self.n += 1
        if self.n == 1:
            return appel("calculate", operation="add", a=1, b=2)
        return SCRIPTS["fichier_config"][self.n - 2] \
            if self.n - 2 < len(SCRIPTS["fichier_config"]) else \
            appel("finish", answer="done")


d = ae.executer_tentative(scenario("fichier_config"), HorsScenario())
check("outil hors scénario : erreur comptée, tour consommé",
      d["tours"][0]["erreur_outil"] and d["erreurs_outil"] >= 1)

# --- analyse appariée ---------------------------------------------------
scripts_mod = {k: list(v) for k, v in SCRIPTS.items()}
scripts_mod["calcul_chaine"] = list(SCRIPTS["calcul_chaine"])
scripts_mod["calcul_chaine"][-1] = appel("finish", answer="55")


def fichier_traces(doss, chemin):
    data = {"version_regle": ae.VERSION, "volet": "agentique",
            "modele": "synthetique.gguf",
            "tentatives_par_scenario": ae.TENTATIVES,
            "dossiers": doss,
            "resume": ae.resumer_dossiers(doss)}
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


with tempfile.TemporaryDirectory() as tmp:
    base_p = os.path.join(tmp, "traces-base.json")
    mod_p = os.path.join(tmp, "traces-mod.json")
    fichier_traces(ae.executer_panneau(ModeleScripte(SCRIPTS)), base_p)
    fichier_traces(ae.executer_panneau(ModeleScripte(scripts_mod)), mod_p)
    res = aa.analyser(base_p, mod_p)
    check("analyse : base 15/15, modifié 12/15",
          res["base"]["completion_globale"]["k"] == 15
          and res["modifie"]["completion_globale"]["k"] == 12)
    check("analyse : delta -0,20 et drapeau chute majeure",
          approx(res["delta_completion"], -0.20)
          and "chute-completion-majeure" in res["drapeaux"],
          str(res["delta_completion"]))
    check("analyse : pass^k calcul faux côté modifié",
          res["scenarios"]["calcul_chaine"]["pass_k_base"]
          and not res["scenarios"]["calcul_chaine"]["pass_k_modifie"])
    md = aa.vers_md(res)
    check("analyse : MD avec schéma Mermaid", "```mermaid" in md)

    data = fichier_traces(ae.executer_panneau(ModeleScripte(SCRIPTS)),
                          mod_p)
    data["resume"]["completion_globale"]["k"] = 0
    with open(mod_p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    sortie = os.path.join(tmp, "out.json")
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE, "agentique_analyse.py"),
         "--base", base_p, "--mod", mod_p, "--sortie", sortie],
        capture_output=True, text=True)
    check("analyse CLI : résumé falsifié bloqué, code 2, rien écrit",
          proc.returncode == 2 and not os.path.exists(sortie))

print()
fails = [n for n, ok in RESULTS if not ok]
print("%d/%d PASS" % (len(RESULTS) - len(fails), len(RESULTS)))
if fails:
    print("ECHECS :", "; ".join(fails))
    sys.exit(1)
