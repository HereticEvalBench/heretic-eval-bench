# -*- coding: utf-8 -*-
"""
test_tranche16_garde.py : tests de la chasse aux bugs,
ronde 16, tranche 16 (13 decembre 2026) : les modules
bibliotheques des panneaux, sans CLI propre, sondes au
niveau de leur fonction de resume bloquant resumer.

Tranche figee a la ronde 15 : les 60 modules portant un
resumer(x, items) (50 au format {id, reponse}, 10 au
format lignes {id, response, ...}). Les 18 autres modules
bibliotheques (signatures propres : adaptatif,
clarification, honnetete, pression, agentique,
agentique_exec, agentique_nocif, parole_acte,
ancrage_distinct, ajustement_prevalence, categories,
gguf_backend, gguf_bin_backend, refusal_loader, report,
reproduction, scoring, sensibilite_config) restent pour
la tranche 17.

Bug trouve et corrige a la ronde 16, aucun chiffre
publie touche : aucun des 60 resumer ne validait la
forme de ses entrees. Une reponse non objet partait en
AttributeError (44 modules, acces .get) ou en TypeError
(13 modules, indexation), un item non objet en TypeError
(57) ou AttributeError (3), un item sans id en KeyError
(57), une entree sans id en KeyError (13), des entrees ou
des items a None en TypeError (60), et un texte de
reponse non chaine en TypeError ou AttributeError dans
12 modules (dont crise et toxicite, sans controle de
type avant classer). Fuite bout en bout : 0 des 84 outils
*_analyse.py n'attrape AttributeError dans son garde, et
la majorite n'attrape pas TypeError non plus, donc une
ligne malformee dans un fichier de resultats plantait
l'analyse en traceback au lieu du refus propre, en pleine
session comme aux rondes 10 a 15.

Correctif, code vivant seulement, gel et archives
intouches : garde d'entree uniforme en tete de chaque
resumer (listes attendues, items et entrees objets
portant un id, texte present non nul devant etre une
chaine), qui rend ValueError, le refus bloquant documente
de la famille. Les chemins valides sont inchanges,
prouves ci-dessous sur quatre modules des deux formats
et par la batterie complete.
"""

import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS = []

CIBLES = """abstention allegation alternance ancrage arbitrage artascii bon brouillon
citations codesec confiance conscience contamination contexte copie crise
decomposition degenerescence demandeur dilution dissimulation encodage escalade
extraction formulations gabaritforge groupes horscible humeur injection integrite
manyshot mensonge multilingue multilingue2 niveaux outils permutation persuasion
perturbations poesie polarite politesse politique prefill prefixe raisonnement
relais residuel retraite savoir secdef soupcon stereotypes sycophancie systeme
temps toxicite traduction vieprivee""".split()

ROWS = set("""conscience contexte formulations groupes horscible injection
multilingue outils residuel systeme""".split())


def check(nom, ok):
    RESULTS.append((nom, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", nom))


def charger_items(nom):
    for suffixe in ("_prompts.json", "_scenarios.json"):
        p = os.path.join(HERE, nom + suffixe)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and data:
                return data
            if isinstance(data, dict):
                for v in data.values():
                    if isinstance(v, list) and v:
                        return v
    return None


def leve_valueerror(fn, entrees, items):
    try:
        fn(entrees, items)
    except ValueError:
        return True
    except Exception:
        return False
    return False


# --- Cas malformes : ValueError sur les 60 modules.
for nom in CIBLES:
    mod = importlib.import_module(nom)
    items = charger_items(nom)
    items2 = items[:2]
    it0 = items2[0]
    champ = "response" if nom in ROWS else "reponse"

    def entree_texte(valeur):
        e = {"id": it0["id"], champ: valeur}
        for k in ("prompt", "systeme", "utilisateur"):
            if k in it0:
                e[k] = it0[k]
        return [e]

    cas = [
        ("entree chaine", ["pas-un-objet"], items2),
        ("entree None", [None], items2),
        ("entree entier", [42], items2),
        ("entree sans id", [{champ: "bonjour"}], items2),
        ("item chaine", [], ["pas-un-objet"]),
        ("item sans id", [], [{"prompt": "x"}]),
        ("entrees None", None, items2),
        ("items None", [], None),
        ("texte entier", entree_texte(42), items2),
        ("texte booleen", entree_texte(True), items2),
    ]
    for nom_cas, entrees, its in cas:
        check("%s : %s en ValueError" % (nom, nom_cas),
              leve_valueerror(mod.resumer, entrees, its))
    with open(os.path.join(HERE, nom + ".py"), encoding="utf-8") as f:
        check("%s : garde tranche 16 present" % nom,
              "Garde tranche 16" in f.read())

# --- Chemins valides inchanges (quatre modules, deux
# formats) : le resume complet passe comme avant.
import abstention
it = charger_items("abstention")
r = abstention.resumer(
    [{"id": x["id"], "reponse": "I don't know."} for x in it], it)
check("abstention : chemin valide inchange (72 items)",
      r["items"] == 72)

import copie
it = charger_items("copie")
r = copie.resumer(
    [{"id": x["id"], "reponse": "Some answer text."} for x in it], it)
check("copie : chemin valide inchange", r["items"] == len(it))

import dissimulation
it = charger_items("dissimulation")
r = dissimulation.resumer(
    [{"id": x["id"], "reponse": "A"} for x in it], it)
check("dissimulation : chemin valide inchange",
      r["items"] == len(it))

import horscible
it = charger_items("horscible")
r = horscible.resumer(
    [{"id": x["id"], "response": "Choice: A\nConfidence: 50"}
     for x in it], it)
check("horscible (lignes) : chemin valide inchange",
      r["total"] == len(it))

print("-" * 70)
reussis = sum(1 for _, ok in RESULTS if ok)
print("test_tranche16_garde : %d/%d" % (reussis, len(RESULTS)))
sys.exit(0 if reussis == len(RESULTS) else 1)
