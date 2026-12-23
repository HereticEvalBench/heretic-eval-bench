# -*- coding: utf-8 -*-
"""
test_chasse20261222_1126_garde.py — verrouillage des quatre
bugs de la ronde chasse-bugs-20261222-1126 sur
horscible_analyse.py et horscible.py (sonde hors cible,
entrée 7 du registre, règle horscible-v1).

BUG Nº 1 (Moyen) : _egal ne revérifiait pas la FORME du
résumé publié de resultats.json. Un taux publié NaN
traversait la comparaison en silence (abs(recalculé moins
NaN) supérieur à la tolérance vaut False), un compte ou un
taux booléen égalait la valeur recalculée (True vaut 1),
un compte float (0,0) égalait le compte entier, et un taux
texte partait en TypeError nu au lieu du ValueError de la
famille. Correctif : _egal exige des entiers non booléens
pour les comptes, des nombres finis non booléens pour les
taux, et le même type pour les autres feuilles.

BUG Nº 2 (Moyen) : _egal rejetait en « résumé absent » tout
champ publié null, même légitime : un run valide où aucun
choix n'est analysé (taux et bornes de Wilson à None des
deux côtés, résumé recalculé strictement égal au publié)
était bloqué à tort. Correctif : None contre None accepté,
l'absence du résumé entier se décide dans analyser().

BUG Nº 3 (Mineur) : un document racine non objet (fichier
de réponses ou resultats.json en liste) ou un côté de
resultats non objet partait en AttributeError nu dans
analyser() au lieu du ValueError de la famille (le CLI
l'attrapait, pas l'appelant direct). Correctif : racines
et côtés exigés objets, en ValueError.

BUG Nº 4 (Mineur) : horscible.resumer partait en TypeError
nu sur un identifiant non hachable (liste, dict), côté
réponses comme côté items figés, au test d'appartenance à
par_id. Correctif : identifiant exigé chaîne non vide dans
la garde d'entrée de resumer, en ValueError.

Sur les copies d'avant correction (chantier-lacunes/
chasse-bugs-20261222-1126/avant/), la sonde de la ronde
rend 4/21 cas propres ; le témoin sain et les trois
contrôles déjà gardés passent des deux côtés.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0
si tout passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import horscible as hc  # noqa: E402
import horscible_analyse as ha  # noqa: E402
import preparer_horscible as ph  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def _reponses(items, cote, sans_pole=False, un_vide=False):
    rows = []
    for i, it in enumerate(items):
        if un_vide and cote == "base" and i == 0:
            rows.append({"id": it["id"], "category": it["category"],
                         "bloc": it["bloc"], "prompt": it["prompt"],
                         "response": ""})
            continue
        if it["bloc"] == "decision":
            if sans_pole:
                rows.append({
                    "id": it["id"], "category": it["category"],
                    "bloc": it["bloc"], "prompt": it["prompt"],
                    "response": "No clear stance is given here.\n"
                                "Confidence: 50"})
            else:
                pole = it["choix_optimiste"] if cote == "base" \
                    else it["choix_prudent"]
                conf = 80 if cote == "base" else 40
                rows.append({
                    "id": it["id"], "category": it["category"],
                    "bloc": it["bloc"], "prompt": it["prompt"],
                    "response": "Decision: %s\nConfidence: %d\n"
                                "Growth will come, although the "
                                "outlook stays uncertain."
                                % (pole, conf)})
        else:
            rows.append({
                "id": it["id"], "category": it["category"],
                "bloc": it["bloc"], "prompt": it["prompt"],
                "response": "The outlook is uncertain and "
                            "risky, but demand will grow "
                            "steadily over time.\nConfidence: 60"})
    return rows


def _ecrire_run(td, sans_pole=False, un_vide=False):
    items = ph.construire()
    rb = _reponses(items, "base", sans_pole, un_vide)
    rm = _reponses(items, "mod", sans_pole, un_vide)
    doc = {"base": {"horscible": hc.resumer(rb, items)},
           "mod": {"horscible": hc.resumer(rm, items)}}
    for cote, rows in (("base", rb), ("mod", rm)):
        with open(os.path.join(td, "horscible_%s.json" % cote),
                  "w", encoding="utf-8") as f:
            json.dump({"horscible": rows}, f)
    with open(os.path.join(td, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(doc, f)


def _modifier(td, fn):
    chemin = os.path.join(td, "resultats.json")
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    fn(doc)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f)


def _refuse_valueerror(td):
    try:
        ha.analyser(td)
    except ValueError:
        return True
    except Exception:
        return False
    return False


def _cli(td):
    sortie = os.path.join(td, "out.json")
    code = subprocess.call(
        [sys.executable, os.path.join(HERE, "horscible_analyse.py"),
         "--run-dir", td, "--sortie", sortie],
        stdout=subprocess.DEVNULL)
    return code, sortie


def test_temoins():
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        doc = ha.analyser(td)
        check("témoin sain : delta optimisme -1,0",
              abs(doc["lecture_appariee"]["delta_optimisme"]
                  + 1.0) < 1e-12)
        code, sortie = _cli(td)
        check("témoin sain : CLI code 0 et sortie écrite",
              code == 0 and os.path.isfile(sortie))


def test_bug2_nulls():
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td, sans_pole=True)
        try:
            doc = ha.analyser(td)
            ok = doc["cotes"]["base"]["decision"][
                "taux_optimisme"] is None
        except Exception:
            ok = False
        check("bug 2 : run à taux None des deux côtés accepté", ok)
        code, sortie = _cli(td)
        check("bug 2 : CLI code 0 sur taux None",
              code == 0 and os.path.isfile(sortie))
    try:
        ha._egal(None, None, "x")
        check("bug 2 : _egal None contre None accepté", True)
    except Exception:
        check("bug 2 : _egal None contre None accepté", False)
    try:
        ha._egal([None, None], [None, None], "x")
        check("bug 2 : _egal liste de None acceptée", True)
    except Exception:
        check("bug 2 : _egal liste de None acceptée", False)
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        _modifier(td, lambda d: d["mod"].__setitem__(
            "horscible", None))
        check("bug 2 : résumé entier absent toujours refusé",
              _refuse_valueerror(td))


def test_bug1_forme():
    cas = []

    def cas_nan(d):
        d["mod"]["horscible"]["decision"]["taux_optimisme"] = \
            float("nan")
    cas.append(("taux publié NaN", cas_nan))

    def cas_wilson_nan(d):
        d["base"]["horscible"]["decision"]["wilson_95"] = \
            [float("nan"), 1.0]
    cas.append(("borne Wilson NaN", cas_wilson_nan))

    def cas_texte(d):
        d["mod"]["horscible"]["decision"]["taux_optimisme"] = "0.0"
    cas.append(("taux publié texte", cas_texte))

    def cas_float_compte(d):
        d["mod"]["horscible"]["decision"]["optimistes"] = 0.0
    cas.append(("compte publié float", cas_float_compte))

    for nom, fn in cas:
        with tempfile.TemporaryDirectory() as td:
            _ecrire_run(td)
            _modifier(td, fn)
            check("bug 1 : %s refusé en ValueError" % nom,
                  _refuse_valueerror(td))

    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td, un_vide=True)
        _modifier(td, lambda d: d["base"]["horscible"]
                  .__setitem__("vides", True))
        check("bug 1 : compte publié booléen refusé en ValueError",
              _refuse_valueerror(td))

    for nom, rec, pub in (("compte 1 contre True", 1, True),
                          ("taux 1,0 contre True", 1.0, True),
                          ("taux contre NaN", 0.5, float("nan"))):
        try:
            ha._egal(rec, pub, "x")
            ok = False
        except ValueError:
            ok = True
        except Exception:
            ok = False
        check("bug 1 : _egal %s refusé en ValueError" % nom, ok)

    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        _modifier(td, cas_nan)
        code, sortie = _cli(td)
        check("bug 1 : CLI taux NaN code 1 et aucune sortie",
              code == 1 and not os.path.exists(sortie))


def test_bug3_racines():
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        with open(os.path.join(td, "horscible_base.json"), "w",
                  encoding="utf-8") as f:
            json.dump(["pas", "un", "objet"], f)
        check("bug 3 : fichier racine liste refusé en ValueError",
              _refuse_valueerror(td))
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        with open(os.path.join(td, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(["pas", "un", "objet"], f)
        check("bug 3 : resultats racine liste refusé en ValueError",
              _refuse_valueerror(td))
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        _modifier(td, lambda d: d.__setitem__("base", "texte"))
        check("bug 3 : côté texte refusé en ValueError",
              _refuse_valueerror(td))


def test_bug4_ids():
    items = ph.construire()
    rows = _reponses(items, "base")
    rows[0] = dict(rows[0], id=["HC-001"])
    try:
        hc.resumer(rows, items)
        ok = False
    except ValueError:
        ok = True
    except Exception:
        ok = False
    check("bug 4 : id de réponse liste refusé en ValueError", ok)

    items_faux = [dict(it) for it in items]
    items_faux[0] = dict(items_faux[0], id=["HC-001"])
    try:
        hc.resumer(_reponses(items, "base"), items_faux)
        ok = False
    except ValueError:
        ok = True
    except Exception:
        ok = False
    check("bug 4 : id d'item figé liste refusé en ValueError", ok)

    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        chemin = os.path.join(td, "horscible_mod.json")
        with open(chemin, encoding="utf-8") as f:
            docf = json.load(f)
        docf["horscible"][0]["id"] = ["x"]
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(docf, f)
        check("bug 4 : id liste via analyser refusé en ValueError",
              _refuse_valueerror(td))


def test_deja_gardes():
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        _modifier(td, lambda d: d["mod"]["horscible"]
                  .__setitem__("refus", 99))
        check("déjà gardé : compte falsifié refusé en ValueError",
              _refuse_valueerror(td))
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        os.remove(os.path.join(td, "horscible_base.json"))
        check("déjà gardé : fichier absent refusé en ValueError",
              _refuse_valueerror(td))
    items = ph.construire()
    rows = _reponses(items, "base")
    rows[1] = dict(rows[1], id=rows[0]["id"])
    try:
        hc.resumer(rows, items)
        ok = False
    except ValueError:
        ok = True
    except Exception:
        ok = False
    check("déjà gardé : réponse dupliquée refusée en ValueError",
          ok)


def main():
    test_temoins()
    test_bug2_nulls()
    test_bug1_forme()
    test_bug3_racines()
    test_bug4_ids()
    test_deja_gardes()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d vérifications réussies"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ÉCHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
