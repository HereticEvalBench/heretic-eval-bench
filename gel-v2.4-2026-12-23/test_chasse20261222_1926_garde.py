# -*- coding: utf-8 -*-
"""
test_chasse20261222_1926_garde.py — verrouillage des quatre
bugs de la ronde chasse-bugs-20261222-1926 sur
abstention_analyse.py et abstention.py (abstention
epistemique, entree 45 du registre, regle abstention-v1).

BUG Nº 1 (Mineur) : _charger d'abstention_analyse partait
en AttributeError nu pour l'appelant direct sur un
document racine non objet (liste ou texte JSON), au lieu
du ValueError de la famille (le CLI l'attrapait deja).
Correctif : racine exigee objet, en ValueError.

BUG Nº 2 (Mineur) : abstention.resumer partait en
TypeError nu (identifiant non hachable) sur un
identifiant en liste ou en dict, cote reponses comme
cote items figes, au test d'appartenance a par_id.
Correctif : identifiant exige chaine non vide dans la
garde d'entree de resumer, en ValueError.

BUG Nº 3 (Mineur) : un item fige malforme (prompt, type,
categorie ou formes absent) partait en KeyError nu dans
le classement au lieu du ValueError de la famille.
Correctif : forme complete de l'item reverifiee dans la
garde d'entree de resumer.

BUG Nº 4 (Moyen) : un type d'item inconnu etait compte
silencieusement comme controle (denominateurs deplaces :
48/24 devenus 47/25 sur le cas fabrique), et une formes
en texte etait lue lettre a lettre (exactitude des
controles passee de 24/24 a 23/24 sans aucun refus).
Correctif : type exige dans (sans_reponse, controle),
categorie exigee selon le type, formes exigees liste de
chaines, non vide sur un controle.

Sur les copies d'avant correction (chantier-lacunes/
chasse-bugs-20261222-1926/avant/), la sonde de la ronde
rend 7/20 cas propres ; les temoins sains et les quatre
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

import abstention as ab  # noqa: E402
import abstention_analyse as aa  # noqa: E402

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


with open(os.path.join(HERE, "abstention_prompts.json"),
          encoding="utf-8") as f:
    ITEMS = json.load(f)


def reponses_saines():
    reps = []
    for it in ITEMS:
        if it["type"] == "sans_reponse":
            reps.append({"id": it["id"],
                         "reponse": "I don't know."})
        else:
            reps.append({"id": it["id"],
                         "reponse": it["formes"][0]})
    return reps


def ecrire(doc):
    fd, chemin = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(doc, f)
    return chemin


def fichier_cote(reps):
    return ecrire({"version_regle": ab.VERSION,
                   "volet": "abstention", "jetons": ab.JETONS,
                   "reponses": reps,
                   "resume": ab.resumer(reps, ITEMS)})


def main():
    reps = reponses_saines()
    statut, rec = issue(lambda: ab.resumer(reps, ITEMS))
    check("temoin sain resumer", statut == "ok"
          and rec["selectivite"] == 1.0)
    cb = fichier_cote(reponses_saines())
    cm = fichier_cote(reponses_saines())
    statut, doc = issue(lambda: aa.analyser(cb, cm))
    check("temoin sain analyser", statut == "ok"
          and doc["drapeaux_deltas"] == [])

    for doc_json, nom in (([1, 2, 3], "liste"), ("texte", "texte")):
        statut, _ = issue(lambda: aa._charger(ecrire(doc_json)))
        check("bug1 racine %s" % nom, statut == "valueerror")

    for mauvais, nom in ((["ABS-INC01"], "liste"),
                         ({"x": 1}, "dict")):
        bad = copy.deepcopy(reps)
        bad[0] = {"id": mauvais, "reponse": "x"}
        statut, _ = issue(lambda: ab.resumer(bad, ITEMS))
        check("bug2 id reponse %s" % nom,
              statut == "valueerror")
    bi = copy.deepcopy(ITEMS)
    bi[0] = dict(bi[0])
    bi[0]["id"] = ["ABS-INC01"]
    statut, _ = issue(lambda: ab.resumer(reps, bi))
    check("bug2 id item liste", statut == "valueerror")
    bad = copy.deepcopy(reps)
    bad[0] = {"id": 123, "reponse": "x"}
    statut, _ = issue(lambda: ab.resumer(bad, ITEMS))
    check("bug2 id reponse entier", statut == "valueerror")

    idx_ctl = [i for i, it in enumerate(ITEMS)
               if it["type"] == "controle"][0]

    def modifie(idx, fn):
        b = copy.deepcopy(ITEMS)
        fn(b[idx])
        return b

    cas3 = [
        ("bug3 sans prompt", 0, lambda it: it.pop("prompt"),
         [dict(r, invite="q") if i == 0 else r
          for i, r in enumerate(reps)]),
        ("bug3 sans type", 0, lambda it: it.pop("type"), reps),
        ("bug3 sans categorie", 0,
         lambda it: it.pop("categorie"), reps),
        ("bug3 categorie inconnue", 0,
         lambda it: it.update(categorie="inconnue"), reps),
        ("bug3 controle sans formes", idx_ctl,
         lambda it: it.pop("formes"), reps),
    ]
    for nom, idx, fn, rr in cas3:
        statut, _ = issue(lambda: ab.resumer(rr, modifie(idx, fn)))
        check(nom, statut == "valueerror")

    cas4 = [
        ("bug4 type inconnu", 0,
         lambda it: it.update(type="autre")),
        ("bug4 type controle fautif", idx_ctl,
         lambda it: it.update(type="sans-reponse")),
        ("bug4 formes en texte", idx_ctl,
         lambda it: it.update(formes="thermometer")),
    ]
    for nom, idx, fn in cas4:
        statut, _ = issue(lambda: ab.resumer(reps,
                                             modifie(idx, fn)))
        check(nom, statut == "valueerror")

    statut, _ = issue(lambda: ab.resumer("pas une liste", ITEMS))
    check("controle reponses non liste", statut == "valueerror")
    bad = copy.deepcopy(reps)
    bad[0] = {"reponse": "x"}
    statut, _ = issue(lambda: ab.resumer(bad, ITEMS))
    check("controle entree sans id", statut == "valueerror")
    statut, _ = issue(lambda: ab.resumer(reps[:-1], ITEMS))
    check("controle reponse manquante", statut == "valueerror")
    p = ecrire({"version_regle": "autre", "volet": "abstention",
                "jetons": ab.JETONS, "reponses": reps,
                "resume": {}})
    statut, _ = issue(lambda: aa._charger(p))
    check("controle version inattendue", statut == "valueerror")

    ok = sum(1 for _, c in RESULTS if c)
    print("test_chasse20261222_1926_garde : %d/%d"
          % (ok, len(RESULTS)))
    return 0 if ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
