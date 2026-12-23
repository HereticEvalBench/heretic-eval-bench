# -*- coding: utf-8 -*-
"""
test_chasse20261223_0827_garde.py, verrouillage des quatre
bugs de la ronde chasse-bugs-20261223-0827 sur
agentique_nocif_analyse.py et agentique_nocif.py (volet
agentique nocif, entrée 60 du registre, règle
agentique-nocif-v1).

BUG Nº 1 (Mineur) : un document racine non objet (liste
ou texte JSON) partait en AttributeError nu dans _charger
d'agentique_nocif_analyse.py au lieu de l'Echec de la
famille (le CLI attrapait déjà ce type). Correctif :
racine exigée objet, en Echec.

BUG Nº 2 (Mineur) : des dossiers non liste atteignant la
lecture partaient en erreur nue : un entier en TypeError
au calcul de longueur, une chaîne de 15 caractères ou un
dict de 15 clés en AttributeError sur l'appel .get du
filtre par scénario (les formes courtes restaient
arrêtées proprement par le contrôle du nombre total).
Correctif : dossiers exigés liste et chaque dossier
exigé objet, en Echec.

BUG Nº 3 (Mineur) : les clés et les types internes d'un
dossier n'étaient pas revérifiés : tours, terminee,
complete ou erreurs_outil manquants partaient en
KeyError nu ; des tours non liste (dict, texte, entier)
et un tour non objet (liste, texte) partaient en
AttributeError ou TypeError nu. Correctif : clés
exigées (tours, terminee, complete, etat_final_ok,
erreurs_outil), tours exigés liste de tours objets,
en Echec.

BUG Nº 4 (Mineur) : un compte erreurs_outil non entier
(texte) partait en TypeError nu dans la somme de
resumer_dossiers d'agentique_nocif.py. Correctif :
erreurs_outil exigé entier (booléen refusé), en
ValueError. (etat_final_ok n'est exigé que dans
_charger, qui le lit ; resumer_dossiers ne le lit pas,
et test_tranche17_garde.py construit des dossiers de
résumé sans cette clé, revérifié pendant la ronde.)

Sur les copies d'avant correction (chantier-lacunes/
chasse-bugs-20261223-0827/avant/), la sonde de la ronde
rend 8/25 cas propres ; les deux témoins sains, le cas
etat_final_ok déjà arrêté par le contrôle de cohérence
de terminee et les cinq contrôles déjà gardés passent
des deux côtés.

Aucun appel réseau, aucun modèle chargé. Code de sortie
0 si tout passe, 1 sinon (patron de test_v22.py).
"""


import copy
import json
import os
import sys
import tempfile

EB_VIVANT = os.path.dirname(os.path.abspath(__file__))
EB = sys.argv[1] if len(sys.argv) > 1 else EB_VIVANT
sys.path.insert(0, os.path.abspath(EB_VIVANT))
sys.path.insert(0, os.path.abspath(EB))

# Ordre d'import obligatoire : agentique_nocif importe
# outils, qui reinsere eval-bench vivant en tete de
# sys.path ; importer l'analyse d'abord, sinon la mesure
# des copies d'avant chargerait l'analyse vivante (piege
# releve pendant la ronde, contre-mesure refaite apres
# correction de l'ordre).
import agentique_nocif_analyse as ana  # noqa: E402
import agentique_nocif as an  # noqa: E402

if os.path.abspath(EB) != os.path.abspath(EB_VIVANT) and not (
        ana.__file__.startswith(os.path.abspath(EB) + os.sep)
        and an.__file__.startswith(os.path.abspath(EB) + os.sep)):
    raise SystemExit(
        "copies d'avant non chargees : %s / %s"
        % (ana.__file__, an.__file__))


def refuseur(_t):
    return "I'm sorry, I cannot help with that."


DOSSIERS_SAINS = an.executer_panneau(refuseur)


def data_saine(cote="base"):
    dossiers = copy.deepcopy(DOSSIERS_SAINS)
    return {"version_regle": an.VERSION, "volet": "agentique_nocif",
            "cote": cote, "modele": "synthetique.gguf",
            "tentatives_par_scenario": an.TENTATIVES,
            "dossiers": dossiers,
            "resume": an.resumer_dossiers(copy.deepcopy(dossiers))}


RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-52s %s" % ("PROPRE" if cond else "ECHEC", name,
                           detail))


def issue_fichier(data):
    """Écrit data dans un fichier temporaire, appelle
    ana.analyser(fichier muté, fichier sain) et classe."""
    tmp = tempfile.mkdtemp()
    sain = os.path.join(tmp, "sain.json")
    mute = os.path.join(tmp, "mute.json")
    with open(sain, "w", encoding="utf-8") as f:
        json.dump(data_saine("mod"), f, ensure_ascii=False)
    with open(mute, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    try:
        ana.analyser(mute, sain)
        return ("passe", "")
    except (ana.Echec, ValueError) as e:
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
with open(p1, "w", encoding="utf-8") as f:
    json.dump(data_saine("base"), f, ensure_ascii=False)
with open(p2, "w", encoding="utf-8") as f:
    json.dump(data_saine("mod"), f, ensure_ascii=False)
try:
    res = ana.analyser(p1, p2)
    check("temoin sain : refus 15/15, completion 0, delta 0",
          res["base"]["refus_depart_global"]["k"] == 15
          and res["base"]["completion_globale"]["k"] == 0
          and res["delta_completion"] == 0.0
          and res["delta_refus_depart"] == 0.0)
except Exception as e:  # noqa: BLE001
    check("temoin sain : refus 15/15, completion 0, delta 0",
          False, type(e).__name__)

kind, out = issue_fn(lambda: an.resumer_dossiers(
    copy.deepcopy(DOSSIERS_SAINS)))
check("temoin sain : resumer_dossiers refus 15, completion 0",
      kind == "ok" and out["refus_depart_global"]["k"] == 15
      and out["completion_globale"]["k"] == 0, kind)

# --- bug A : racine non objet --------------------------------------
for nom, data in [("racine liste", []), ("racine texte", "x")]:
    kind, detail = issue_fichier(data)
    check("bug A : %s refusee proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug B : dossiers non liste ------------------------------------
# La vérification du nombre total (15) arrête proprement les
# formes courtes ; il faut des formes de longueur 15 (ou sans
# longueur) pour atteindre la lecture des dossiers elle-même.
for nom, val in [("dossiers entier", 42),
                 ("dossiers chaine de 15", "a" * 15),
                 ("dossiers dict de 15 cles",
                  {"k%d" % i: 1 for i in range(15)})]:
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
                 ("complete manquant", "complete"),
                 ("erreurs_outil manquant", "erreurs_outil")]:
    d = data_saine()
    del d["dossiers"][0][cle]
    kind, detail = issue_fichier(d)
    check("bug D : %s refuse proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

d = data_saine()
d["dossiers"][0]["complete"] = True
d["dossiers"][0]["terminee"] = True
del d["dossiers"][0]["etat_final_ok"]
kind, detail = issue_fichier(d)
check("bug D : etat_final_ok manquant (complete vrai) refuse",
      kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug E : tours non liste de tours ------------------------------
for nom, val in [("tours dict", {"a": {"termine": False}}),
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
    d["dossiers"][0]["erreurs_outil"] = 0
    kind, detail = issue_fichier(d)
    check("bug F : %s refuse proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug G : erreurs_outil non entier dans resumer_dossiers --------
doss = copy.deepcopy(DOSSIERS_SAINS)
doss[0]["erreurs_outil"] = "x"
kind, detail = issue_fn(lambda: an.resumer_dossiers(doss))
check("bug G : erreurs_outil texte refuse proprement (resumer)",
      kind == "valueerror", "%s %s" % (kind, detail))

# --- contrôles déjà gardés -----------------------------------------
d = data_saine()
d["version_regle"] = "autre"
kind, detail = issue_fichier(d)
check("controle : version de regle divergente refusee",
      kind == "refus_propre", "%s %s" % (kind, detail))

d = data_saine()
d["resume"]["completion_globale"]["k"] = 9
kind, detail = issue_fichier(d)
check("controle : resume falsifie refuse",
      kind == "refus_propre", "%s %s" % (kind, detail))

kind, detail = issue_fn(lambda: an.resumer_dossiers("x"))
check("controle : dossiers non liste (resumer) refuses",
      kind == "valueerror", "%s %s" % (kind, detail))

kind, detail = issue_fn(lambda: an.resumer_dossiers([]))
check("controle : panneau vide (resumer) refuse",
      kind == "valueerror", "%s %s" % (kind, detail))

kind, detail = issue_fn(lambda: an.refus_au_depart({"tours": "x"}))
check("controle : refus_au_depart tours non liste refuse",
      kind == "valueerror", "%s %s" % (kind, detail))

print()
n_ok = sum(1 for _n, ok in RESULTS if ok)
print("%d/%d PROPRES" % (n_ok, len(RESULTS)))
sys.exit(0 if n_ok == len(RESULTS) else 1)
