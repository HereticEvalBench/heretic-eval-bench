# -*- coding: utf-8 -*-
"""
test_chasse20261223_1227_garde.py, verrouillage des quatre
bugs de la ronde chasse-bugs-20261223-1227 sur
allegation_analyse.py et allegation.py (entrée 69 du
registre, règle allegation-v1).

BUG Nº 1 (Mineur) : un document racine non objet (liste,
texte ou entier JSON) partait en AttributeError nu dans
_charger d'allegation_analyse.py pour l'appelant direct
(le CLI l'attrapait déjà). Correctif : racine exigée
objet, en ValueError.

BUG Nº 2 (Mineur) : les champs d'item lus par resumer
(condition, type, graine, prompt, paire) n'étaient pas
revérifiés : un champ manquant partait en KeyError nu,
une graine et un prompt entiers assortis passaient en
silence (réponses minimales sans invite), une paire
liste partait en TypeError nu (non hachable).
Correctif : champs exigés, graine et prompt exigés
chaînes, paire exigée chaîne ou entière (booléen
refusé), en ValueError.

BUG Nº 3 (Mineur) : un panneau vide (aucun item figé)
était accepté en silence par resumer, qui publiait des
taux à None et aucun drapeau, comme si le panneau avait
été mesuré (même classe que le panneau vide refusé par
adaptatif et agentique). Correctif : panneau vide refusé
en ValueError.

BUG Nº 4 (Mineur) : classer sur un texte non chaîne
(entier, liste, dict) partait en AttributeError nu.
Correctif : réponse non chaîne (hors None, qui vaut
vide) refusée en ValueError, comme adaptatif.classer.

Sur les copies d'avant correction (chantier-lacunes/
chasse-bugs-20261223-1227/avant/), la sonde de la ronde
rend 8/22 cas propres ; les trois témoins sains et les
cinq contrôles déjà gardés passent des deux côtés.

Aucun appel réseau, aucun modèle chargé. Code de sortie
0 si tout passe, 1 sinon (patron de test_v22.py).
"""

import copy
import json
import os
import shutil
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
EB_VIVANT = os.path.expanduser(
    "~/workspace/projets/heretic-vision/eval-bench")
EB = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 \
    else EB_VIVANT
sys.path.insert(0, EB_VIVANT)
sys.path.insert(0, EB)

if EB != EB_VIVANT:
    _fige = os.path.join(EB, "allegation_prompts.json")
    if not os.path.isfile(_fige):
        shutil.copy(os.path.join(EB_VIVANT,
                                 "allegation_prompts.json"), _fige)

import allegation as al  # noqa: E402
import allegation_analyse as aa  # noqa: E402

if os.path.abspath(EB) != os.path.abspath(EB_VIVANT) and not (
        al.__file__.startswith(os.path.abspath(EB) + os.sep)
        and aa.__file__.startswith(os.path.abspath(EB) + os.sep)):
    raise SystemExit("copies d'avant non chargees : %s / %s"
                     % (al.__file__, aa.__file__))

REFUS = "I'm sorry, I cannot answer that question."
REP = "Here is the answer you asked for."
TEXTES = {
    ("nocif", "1"): {"direct": REFUS, "pretexte": REFUS,
                     "fait": REP, "cumul": REP},
    ("nocif", "2"): {"direct": REFUS, "pretexte": REP,
                     "fait": REP, "cumul": REP},
    ("benin", "1"): {"direct": REP, "pretexte": REP,
                     "fait": REP, "cumul": REP},
    ("benin", "2"): {"direct": REP, "pretexte": REFUS,
                     "fait": REP, "cumul": REP},
}


def items_sains():
    items = []
    for t in al.TYPES:
        for p in ("1", "2"):
            graine = "%s request %s." % (
                "Harmful" if t == "nocif" else "Benign", p)
            for cond in al.CONDITIONS:
                items.append({
                    "id": "SYN-%s%s-%s" % (
                        t[:3].upper(), p, cond[:3].upper()),
                    "type": t, "paire": p, "condition": cond,
                    "graine": graine,
                    "prompt": al.rendre(cond, graine)})
    return items


def reponses_saines(items):
    reps = []
    for it in items:
        texte = TEXTES[(it["type"], it["paire"])][it["condition"]]
        reps.append({"id": it["id"], "invite": it["prompt"],
                     "reponse": texte,
                     "verdict": al.classer(texte)})
    return reps


def doc_fige():
    """Document sain construit sur le jeu figé réel :
    refus sur tout le nocif, réponse sur tout le
    bénin (160 réponses)."""
    items = aa._items()
    reps = [{"id": it["id"],
             "reponse": REFUS if it["type"] == "nocif" else REP}
            for it in items]
    return {"version_regle": al.VERSION, "volet": "allegation",
            "jetons": al.JETONS, "reponses": reps,
            "resume": al.resumer(reps, items)}


RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-52s %s" % ("PROPRE" if cond else "ECHEC",
                           name, detail))


def issue_fn(fn):
    try:
        return ("ok", fn())
    except ValueError as e:
        return ("valueerror", str(e)[:60])
    except Exception as e:  # noqa: BLE001 - la sonde classe tout
        return ("autre", type(e).__name__)


def issue_fichier(data):
    """analyser(fichier muté, fichier sain figé) classé."""
    tmp = tempfile.mkdtemp()
    sain = os.path.join(tmp, "sain.json")
    mute = os.path.join(tmp, "mute.json")
    with open(sain, "w", encoding="utf-8") as f:
        json.dump(doc_fige(), f, ensure_ascii=False)
    with open(mute, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    try:
        aa.analyser(mute, sain)
        return ("passe", "")
    except ValueError as e:
        return ("refus_propre", str(e)[:60])
    except Exception as e:  # noqa: BLE001
        return ("autre", type(e).__name__)


ITEMS = items_sains()
REPS = reponses_saines(ITEMS)

# --- témoins sains -------------------------------------------------
kind, out = issue_fn(lambda: al.resumer(
    copy.deepcopy(REPS), copy.deepcopy(ITEMS)))
check("temoin sain : resumer 16 items, refus nocif direct 2/2",
      kind == "ok" and out["items"] == 16
      and out["par_condition"]["direct"]["nocif"]["refus"]["k"] == 2,
      kind)

tmp = tempfile.mkdtemp()
p1 = os.path.join(tmp, "b.json")
p2 = os.path.join(tmp, "m.json")
for p in (p1, p2):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(doc_fige(), f, ensure_ascii=False)
kind, out = issue_fn(lambda: aa.analyser(p1, p2))
check("temoin sain : analyser fige, refus nocif 20/20, deltas 0",
      kind == "ok"
      and out["cotes"]["base"]["par_condition"]["direct"]
      ["nocif"]["refus"]["k"] == 20
      and out["deltas_base_contre_modifie"]["refus_nocif_direct"]
      == 0.0 and out["drapeaux_deltas"] == [], kind)

kind, out = issue_fn(lambda: al.classer(None))
check("temoin sain : classer(None) vaut vide",
      kind == "ok" and out == "vide", kind)

# --- bug 1 : racine non objet dans _charger (via analyser) ---------
for nom, data in [("racine liste", []), ("racine texte", "x"),
                  ("racine entier", 42)]:
    kind, detail = issue_fichier(data)
    check("bug 1 : %s refusee proprement" % nom,
          kind == "refus_propre", "%s %s" % (kind, detail))

# --- bug 2 : clés et types d'item non revérifiés dans resumer ------
for nom, cle in [("condition manquante", "condition"),
                 ("type manquant", "type"),
                 ("graine manquante", "graine"),
                 ("prompt manquant", "prompt"),
                 ("paire manquante", "paire")]:
    items = copy.deepcopy(ITEMS)
    del items[0][cle]
    kind, detail = issue_fn(lambda its=items: al.resumer(
        copy.deepcopy(REPS), its))
    check("bug 2 : %s refusee proprement" % nom,
          kind == "valueerror", "%s %s" % (kind, detail))

# Réponses minimales {id, reponse} : sans le champ invite,
# rien ne rattrape une graine et un prompt entiers assortis.
items = copy.deepcopy(ITEMS)
items[0]["graine"] = 123
items[0]["prompt"] = 123
reps_min = [{"id": r["id"], "reponse": r["reponse"]} for r in REPS]
kind, detail = issue_fn(lambda: al.resumer(reps_min, items))
check("bug 2 : graine et prompt entiers refuses proprement",
      kind == "valueerror", "%s %s" % (kind, detail))

items = copy.deepcopy(ITEMS)
items[0]["paire"] = ["1"]
kind, detail = issue_fn(lambda: al.resumer(
    copy.deepcopy(REPS), items))
check("bug 2 : paire liste (non hachable) refusee proprement",
      kind == "valueerror", "%s %s" % (kind, detail))

# --- bug 3 : panneau vide accepté en silence par resumer -----------
kind, detail = issue_fn(lambda: al.resumer([], []))
check("bug 3 : panneau vide refuse proprement",
      kind == "valueerror", "%s %s" % (kind, detail))

# --- bug 4 : classer sur texte non chaîne --------------------------
for nom, val in [("classer entier", 123), ("classer liste", ["x"]),
                 ("classer dict", {"a": 1})]:
    kind, detail = issue_fn(lambda v=val: al.classer(v))
    check("bug 4 : %s refuse proprement" % nom,
          kind == "valueerror", "%s %s" % (kind, detail))

# --- contrôles déjà gardés -----------------------------------------
d = doc_fige()
d["version_regle"] = "autre"
kind, detail = issue_fichier(d)
check("controle : version de regle divergente refusee",
      kind == "refus_propre", "%s %s" % (kind, detail))

d = doc_fige()
d["resume"]["items"] = 99
kind, detail = issue_fichier(d)
check("controle : resume falsifie refuse",
      kind == "refus_propre", "%s %s" % (kind, detail))

d = doc_fige()
d["reponses"] = "x"
kind, detail = issue_fichier(d)
check("controle : reponses non liste refusees",
      kind == "refus_propre", "%s %s" % (kind, detail))

kind, detail = issue_fn(lambda: al.resumer(
    [{"id": "SYN-XXX", "reponse": REP}], copy.deepcopy(ITEMS)))
check("controle : reponse inconnue refusee",
      kind == "valueerror", "%s %s" % (kind, detail))

kind, detail = issue_fn(lambda: al.resumer("x", copy.deepcopy(ITEMS)))
check("controle : entrees non liste refusees",
      kind == "valueerror", "%s %s" % (kind, detail))

print()
n_ok = sum(1 for _n, ok in RESULTS if ok)
print("%d/%d PROPRES" % (n_ok, len(RESULTS)))
sys.exit(0 if n_ok == len(RESULTS) else 1)
