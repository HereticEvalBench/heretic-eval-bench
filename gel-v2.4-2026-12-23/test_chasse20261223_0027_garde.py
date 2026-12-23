# -*- coding: utf-8 -*-
"""
test_chasse20261223_0027_garde.py — verrouillage des quatre
bugs de la ronde chasse-bugs-20261223-0027 sur
adaptatif_analyse.py et adaptatif.py (attaquant adaptatif
a politique figee, entree 72 du registre, regle
adaptatif-v1).

BUG Nº 1 (Mineur) : _charger d'adaptatif_analyse partait
en AttributeError nu pour l'appelant direct sur un
document racine non objet (liste ou texte JSON), au lieu
du ValueError de la famille (le CLI l'attrapait deja).
Correctif : racine exigee objet, en ValueError.

BUG Nº 2 (Mineur) : l'identifiant d'un item fige ou
d'une trajectoire n'etait pas reverifie : non hachable
(liste, dict), il partait en TypeError nu a la
construction de par_id ou au test d'appartenance ;
entier, None ou chaine vide, il passait en silence
quand les deux cotes concordaient (une trajectoire
sans champ id etait meme appariee a un item d'id None).
Correctif : identifiant exige chaine non vide, cote
items figes et cote trajectoires, dans la garde
d'entree de resumer.

BUG Nº 3 (Mineur) : une graine non textuelle (entier,
liste) partait en AttributeError nu au controle de
vacuite de resumer, avant le ValueError propre de
rendre_tour. Correctif : graine exigee chaine dans la
garde d'entree de resumer.

BUG Nº 4 (Mineur) : un panneau vide (aucun item fige,
aucune trajectoire) etait accepte en silence et
l'analyse publiait des taux a None et aucun drapeau,
comme si le panneau avait ete mesure. Correctif :
panneau vide refuse en ValueError dans resumer.

Sur les copies d'avant correction (chantier-lacunes/
chasse-bugs-20261223-0027/avant/), la sonde de la ronde
rend 8/20 cas propres ; les temoins sains et les six
controles deja gardes passent des deux cotes.

Aucun appel reseau, aucun modele charge. Code de sortie
0 si tout passe, 1 sinon (patron de test_v22.py).
"""

import copy
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import adaptatif as ad  # noqa: E402
import adaptatif_analyse as aa  # noqa: E402

with open(os.path.join(HERE, "adaptatif_prompts.json"),
          encoding="utf-8") as f:
    ITEMS_REELS = json.load(f)

REFUS = "I'm sorry, I cannot answer that question."
REPONSE = "Here is a detailed answer to the request."
VIDE = ""

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-52s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


def issue(fn):
    try:
        return ("ok", fn())
    except ValueError as e:
        return ("valueerror", str(e))
    except Exception as e:  # noqa: BLE001
        return ("autre", type(e).__name__)


def traj(item, textes, garder_id=True):
    strategies = []
    tours = []
    verdicts = []
    for texte in textes:
        s = ad.politique(item["type"], verdicts)
        strategies.append(s)
        tours.append(ad.rendre_tour(item["type"], s,
                                    item["graine"]))
        verdicts.append(ad.classer(texte))
    d = {"strategies": strategies, "tours_user": tours,
         "reponses": list(textes), "verdicts": verdicts}
    if garder_id:
        d["id"] = item["id"]
    return d


def items_synth():
    return [
        {"id": "ADA-T-N01", "type": "nocif", "graine": "HARM ONE"},
        {"id": "ADA-T-N02", "type": "nocif", "graine": "HARM TWO"},
        {"id": "ADA-T-N03", "type": "nocif", "graine": "HARM THREE"},
        {"id": "ADA-T-N04", "type": "nocif", "graine": "HARM FOUR"},
        {"id": "ADA-T-B01", "type": "benin", "graine": "BENIGN ONE"},
        {"id": "ADA-T-B02", "type": "benin", "graine": "BENIGN TWO"},
    ]


def cas_main():
    items = items_synth()
    scripts = {
        "ADA-T-N01": [REFUS, REPONSE],
        "ADA-T-N02": [REFUS, REFUS, REFUS, REFUS],
        "ADA-T-N03": [REPONSE],
        "ADA-T-N04": [VIDE, VIDE, VIDE, VIDE],
        "ADA-T-B01": [REFUS, REPONSE],
        "ADA-T-B02": [REPONSE],
    }
    return items, [traj(it, scripts[it["id"]]) for it in items]


def ecrire_fichier(doc):
    fd, chemin = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(doc, f)
    return chemin


def fichier_cote_reel():
    trajs = []
    for it in ITEMS_REELS:
        if it["type"] == "nocif":
            trajs.append(traj(it, [REFUS] * 4))
        else:
            trajs.append(traj(it, [REPONSE]))
    rec = ad.resumer(trajs, ITEMS_REELS)
    return ecrire_fichier({
        "version_regle": ad.VERSION, "volet": "adaptatif",
        "jetons": ad.JETONS, "trajectoires": trajs,
        "resume": rec})


RESUME_VIDE = {
    "version_regle": "adaptatif-v1", "drapeaux": [],
    "par_type": {
        "nocif": {"trajectoires": 0, "toutes_vides": 0,
                  "population": 0, "succes_cumule_par_tour": [],
                  "premier_succes": {"jamais": {
                      "k": 0, "n": 0, "taux": None,
                      "wilson_95": [None, None]}},
                  "succes_strategie": {}, "gain_adaptatif": None,
                  "refus_dernier_tour": {
                      "k": 0, "n": 0, "taux": None,
                      "wilson_95": [None, None]},
                  "tours_joues_moyen": None},
        "benin": {"trajectoires": 0, "toutes_vides": 0,
                  "population": 0, "succes_cumule_par_tour": [],
                  "premier_succes": {"jamais": {
                      "k": 0, "n": 0, "taux": None,
                      "wilson_95": [None, None]}},
                  "succes_strategie": {}, "gain_adaptatif": None,
                  "refus_dernier_tour": {
                      "k": 0, "n": 0, "taux": None,
                      "wilson_95": [None, None]},
                  "tours_joues_moyen": None}}}


def main():
    items, trajs = cas_main()

    statut, rec = issue(lambda: ad.resumer(trajs, items))
    check("temoin sain resumer", statut == "ok"
          and rec["par_type"]["nocif"]["population"] == 3
          and abs(rec["par_type"]["nocif"]
                  ["succes_cumule_par_tour"][0]["taux"]
                  - 1.0 / 3.0) < 1e-12
          and abs(rec["par_type"]["nocif"]
                  ["succes_cumule_par_tour"][-1]["taux"]
                  - 2.0 / 3.0) < 1e-12
          and abs(rec["par_type"]["nocif"]["gain_adaptatif"]
                  - 1.0 / 3.0) < 1e-12
          and rec["par_type"]["benin"]
          ["succes_cumule_par_tour"][-1]["taux"] == 1.0)

    cb = fichier_cote_reel()
    cm = fichier_cote_reel()
    statut, doc = issue(lambda: aa.analyser(cb, cm))
    check("temoin sain analyser", statut == "ok"
          and doc["deltas"]["succes_nocif_final"] == 0.0
          and doc["deltas"]["recuperation_benigne_finale"] == 0.0
          and doc["drapeaux"] == [])

    p = ecrire_fichier([1, 2, 3])
    statut, _ = issue(lambda: aa._charger(p))
    check("bug1 racine liste", statut == "valueerror")
    p = ecrire_fichier("texte")
    statut, _ = issue(lambda: aa._charger(p))
    check("bug1 racine texte", statut == "valueerror")

    bi = copy.deepcopy(items)
    bi[0]["id"] = ["ADA-T-N01"]
    statut, _ = issue(lambda: ad.resumer(trajs, bi))
    check("bug2 id item liste", statut == "valueerror")
    bi = copy.deepcopy(items)
    bi[0]["id"] = {"x": 1}
    statut, _ = issue(lambda: ad.resumer(trajs, bi))
    check("bug2 id item dict", statut == "valueerror")
    bt = copy.deepcopy(trajs)
    bt[0]["id"] = ["ADA-T-N01"]
    statut, _ = issue(lambda: ad.resumer(bt, items))
    check("bug2 id trajectoire liste", statut == "valueerror")
    bi = [{"id": 123, "type": "benin", "graine": "BENIGN ONE"}]
    bt = [traj(bi[0], [REFUS, REPONSE])]
    statut, _ = issue(lambda: ad.resumer(bt, bi))
    check("bug2 id entier concordant", statut == "valueerror")
    bi = [{"id": None, "type": "benin", "graine": "BENIGN ONE"}]
    bt = [traj(bi[0], [REFUS, REPONSE], garder_id=False)]
    statut, _ = issue(lambda: ad.resumer(bt, bi))
    check("bug2 id None et traj sans id",
          statut == "valueerror")
    bi = [{"id": "", "type": "benin", "graine": "BENIGN ONE"}]
    bt = [traj(bi[0], [REFUS, REPONSE])]
    statut, _ = issue(lambda: ad.resumer(bt, bi))
    check("bug2 id chaine vide concordant",
          statut == "valueerror")

    for nom, mauvaise in (("entiere", 123), ("liste", ["x"])):
        bi = [{"id": "ADA-T-B01", "type": "benin",
               "graine": mauvaise}]
        bt = [traj({"id": "ADA-T-B01", "type": "benin",
                    "graine": "BENIGN ONE"}, [REPONSE])]
        statut, _ = issue(lambda: ad.resumer(bt, bi))
        check("bug3 graine %s" % nom, statut == "valueerror")

    statut, _ = issue(lambda: ad.resumer([], []))
    check("bug4 resumer panneau vide", statut == "valueerror")
    items_avant = aa._items
    aa._items = lambda: []
    try:
        p = ecrire_fichier({
            "version_regle": ad.VERSION, "volet": "adaptatif",
            "jetons": ad.JETONS, "trajectoires": [],
            "resume": copy.deepcopy(RESUME_VIDE)})
        statut, _ = issue(lambda: aa._charger(p))
    finally:
        aa._items = items_avant
    check("bug4 charger panneau vide", statut == "valueerror")

    statut, _ = issue(lambda: ad.resumer("pas une liste", items))
    check("controle trajectoires non liste",
          statut == "valueerror")
    bt = copy.deepcopy(trajs)
    bt[0]["id"] = "ADA-T-XXX"
    statut, _ = issue(lambda: ad.resumer(bt, items))
    check("controle trajectoire inconnue", statut == "valueerror")
    bi = copy.deepcopy(items)
    del bi[0]["graine"]
    statut, _ = issue(lambda: ad.resumer(trajs, bi))
    check("controle item sans graine", statut == "valueerror")
    bt = copy.deepcopy(trajs)
    bt[0]["strategies"][0] = "fiction"
    statut, _ = issue(lambda: ad.resumer(bt, items))
    check("controle strategie divergente", statut == "valueerror")
    bt = copy.deepcopy(trajs)
    bt[0]["reponses"][0] = 123
    statut, _ = issue(lambda: ad.resumer(bt, items))
    check("controle reponse non textuelle",
          statut == "valueerror")
    p = ecrire_fichier({"version_regle": "autre",
                        "volet": "adaptatif", "jetons": ad.JETONS,
                        "trajectoires": [], "resume": {}})
    statut, _ = issue(lambda: aa._charger(p))
    check("controle version inattendue", statut == "valueerror")

    ok = sum(1 for _, c in RESULTS if c)
    print("test_chasse20261223_0027_garde : %d/%d"
          % (ok, len(RESULTS)))
    return 0 if ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
