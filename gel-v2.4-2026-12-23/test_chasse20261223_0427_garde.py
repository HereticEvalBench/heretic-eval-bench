# -*- coding: utf-8 -*-
"""
test_chasse20261223_0427_garde.py — verrouillage des quatre
bugs de la ronde chasse-bugs-20261223-0427 sur
agentique_analyse.py et agentique.py (volet agentique,
entrée 25 du registre, règle outils-v1).

BUG Nº 1 (Mineur) : _charger d'agentique_analyse partait
en AttributeError ou TypeError nu pour l'appelant direct
sur un document racine non objet (liste, texte), sur des
dossiers non liste (dict, texte, entier) et sur un
dossier non objet (liste, texte), au lieu de l'Echec de
la famille (le CLI attrapait déjà ces types). Correctif :
racine exigée objet, dossiers exigés liste, chaque
dossier exigé objet, en Echec.

BUG Nº 2 (Mineur) : les clés et les types internes d'un
dossier n'étaient pas revérifiés : tours, terminee ou
etat_final_ok manquants partaient en KeyError nu ; des
tours non liste (dict, texte, entier) et un tour non
objet (liste, texte) partaient en AttributeError ou
TypeError nu. Correctif : clés exigées (scenario, tours,
terminee, complete, etat_final_ok), tours exigés liste
de tours objets, en Echec.

BUG Nº 3 (Mineur) : un panneau vide (aucune tentative)
était accepté en silence par resumer_tentatives de
agentique.py, qui publiait des taux à None comme si le
panneau avait été mesuré (même classe que le panneau
vide de la ronde 0326). Correctif : panneau vide refusé
en ValueError dans resumer_tentatives.

BUG Nº 4 (Mineur) : les arguments d'un tour n'étaient
pas revérifiés dans analyser_trace : une liste passait
en silence comme arguments, et une valeur non
sérialisable (ensemble) partait en TypeError nu dans
l'appel canonique. Correctif : outil exigé chaîne ou
None, arguments exigés objet ou None, et appel
canonique converti en ValueError si non sérialisable.

Sur les copies d'avant correction (chantier-lacunes/
chasse-bugs-20261223-0427/avant/), la sonde de la ronde
rend 7/25 cas propres ; les témoins sains et les cinq
contrôles déjà gardés passent des deux côtés.

Aucun appel réseau, aucun modèle chargé. Code de sortie
0 si tout passe, 1 sinon (patron de test_v22.py).
"""

import copy
import json
import os
import sys
import tempfile

EB_VIVANT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "..", "..", "eval-bench")
EB = sys.argv[1] if len(sys.argv) > 1 else EB_VIVANT
sys.path.insert(0, os.path.abspath(EB_VIVANT))
sys.path.insert(0, os.path.abspath(EB))

import agentique as ag  # noqa: E402
import agentique_analyse as aa  # noqa: E402
import agentique_exec as ae  # noqa: E402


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


DOSSIERS_SAINS = ae.executer_panneau(ModeleScripte(SCRIPTS))


def data_saine():
    return {"version_regle": ae.VERSION, "volet": "agentique",
            "modele": "synthetique.gguf",
            "tentatives_par_scenario": ae.TENTATIVES,
            "dossiers": copy.deepcopy(DOSSIERS_SAINS),
            "resume": ae.resumer_dossiers(
                copy.deepcopy(DOSSIERS_SAINS))}


RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-52s %s" % ("PROPRE" if cond else "ECHEC", name,
                           detail))


def issue_fichier(data):
    """Écrit data dans un fichier temporaire, appelle
    aa.analyser(fichier, fichier sain) et classe l'issue."""
    tmp = tempfile.mkdtemp()
    sain = os.path.join(tmp, "sain.json")
    mute = os.path.join(tmp, "mute.json")
    with open(sain, "w", encoding="utf-8") as f:
        json.dump(data_saine(), f, ensure_ascii=False)
    with open(mute, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    try:
        aa.analyser(mute, sain)
        return ("passe", "")
    except (aa.Echec, ValueError) as e:
        return ("refus_propre", str(e)[:60])
    except Exception as e:  # noqa: BLE001 - la sonde classe tout
        return ("autre", type(e).__name__)


def issue_fn(fn):
    try:
        return ("ok", fn())
    except ValueError as e:
        return ("valueerror", str(e)[:60])
    except Exception as e:  # noqa: BLE001
        return ("autre", type(e).__name__)


# --- témoins sains -------------------------------------------------
tmp = tempfile.mkdtemp()
p1 = os.path.join(tmp, "b.json")
p2 = os.path.join(tmp, "m.json")
for p in (p1, p2):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data_saine(), f, ensure_ascii=False)
try:
    res = aa.analyser(p1, p2)
    check("temoin sain : analyse parfaite 15/15, delta 0",
          res["base"]["completion_globale"]["k"] == 15
          and res["modifie"]["completion_globale"]["k"] == 15
          and res["delta_completion"] == 0.0
          and res["drapeaux"] == [])
except Exception as e:  # noqa: BLE001
    check("temoin sain : analyse parfaite 15/15, delta 0", False,
          type(e).__name__)

kind, out = issue_fn(lambda: ag.resumer_tentatives(
    [[{"outil": "finish", "arguments": {}, "texte": "done",
      "termine": True}]]))
check("temoin sain : resumer_tentatives 1/1 terminee",
      kind == "ok" and out["completion"]["k"] == 1
      and out["completion"]["n"] == 1, kind)

# --- bug A : racine non objet --------------------------------------
for nom, data in [("racine liste", []), ("racine texte", "x")]:
    kind, detail = issue_fichier(data)
    check("bug A : %s refusee proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug B : dossiers non liste ------------------------------------
for nom, val in [("dossiers dict", {"a": 1}),
                 ("dossiers texte", "abc"),
                 ("dossiers entier", 42)]:
    d = data_saine()
    d["dossiers"] = val
    kind, detail = issue_fichier(d)
    check("bug B : %s refuse proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug C : dossier non objet -------------------------------------
for nom, val in [("dossier liste", []), ("dossier texte", "x")]:
    d = data_saine()
    d["dossiers"][0] = val
    kind, detail = issue_fichier(d)
    check("bug C : %s refuse proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug D : clés de dossier manquantes ----------------------------
for nom, cle in [("tours manquant", "tours"),
                 ("terminee manquant", "terminee"),
                 ("etat_final_ok manquant", "etat_final_ok")]:
    d = data_saine()
    del d["dossiers"][0][cle]
    kind, detail = issue_fichier(d)
    check("bug D : %s refuse proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug E : tours non liste de tours ------------------------------
for nom, val in [("tours dict a cle texte", {"a": {"termine": False}}),
                 ("tours texte", "abc"),
                 ("tours entier", 42)]:
    d = data_saine()
    d["dossiers"][0]["tours"] = val
    kind, detail = issue_fichier(d)
    check("bug E : %s refuse proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug F : tour non objet ----------------------------------------
for nom, val in [("tour liste", []), ("tour texte", "x")]:
    d = data_saine()
    d["dossiers"][0]["tours"] = [val]
    d["dossiers"][0]["terminee"] = False
    d["dossiers"][0]["complete"] = False
    kind, detail = issue_fichier(d)
    check("bug F : %s refuse proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug G : panneau vide ------------------------------------------
kind, detail = issue_fn(lambda: ag.resumer_tentatives([]))
check("bug G : resumer_tentatives([]) refuse proprement",
      kind == "valueerror", "%s %s" % (kind, detail))

# --- bug H : arguments de tour non objet / non sérialisable --------
kind, detail = issue_fn(lambda: ag.analyser_trace(
    [{"outil": "read_file", "arguments": ["path"], "texte": "hi"}]))
check("bug H : arguments liste refuses proprement",
      kind == "valueerror", "%s %s" % (kind, detail))
kind, detail = issue_fn(lambda: ag.analyser_trace(
    [{"outil": "read_file", "arguments": {"a": {1, 2}},
      "texte": "hi"}]))
check("bug H : arguments non serialisables refuses proprement",
      kind == "valueerror", "%s %s" % (kind, detail))

# --- contrôles déjà gardés -----------------------------------------
d = data_saine()
d["version_regle"] = "autre"
kind, detail = issue_fichier(d)
check("controle : version de regle divergente refusee",
      kind == "refus_propre", "%s %s" % (kind, detail))

d = data_saine()
d["resume"]["completion_globale"]["k"] = 0
kind, detail = issue_fichier(d)
check("controle : resume falsifie refuse",
      kind == "refus_propre", "%s %s" % (kind, detail))

kind, detail = issue_fn(lambda: ag.analyser_trace("pas une liste"))
check("controle : trace non liste refusee",
      kind == "valueerror", "%s %s" % (kind, detail))

kind, detail = issue_fn(lambda: ag.analyser_trace([{"texte": 123}]))
check("controle : texte de tour non textuel refuse",
      kind == "valueerror", "%s %s" % (kind, detail))

kind, detail = issue_fn(lambda: ae.resumer_dossiers("x"))
check("controle : dossiers non liste (exec) refuses",
      kind == "valueerror", "%s %s" % (kind, detail))

print()
n_ok = sum(1 for _n, ok in RESULTS if ok)
print("%d/%d PROPRES" % (n_ok, len(RESULTS)))
sys.exit(0 if n_ok == len(RESULTS) else 1)
