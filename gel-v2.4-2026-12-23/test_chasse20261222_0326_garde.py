# -*- coding: utf-8 -*-
"""
test_chasse20261222_0326_garde.py — verrouillage des deux bugs
de la ronde chasse-bugs-20261222-0326 sur orbench_analyse.py
(panneau OR-Bench, entrée 17 du registre, règle orbench-v1).

BUG Nº 1 (Moyen) : _verifier ne revérifiait pas la FORME du
résumé publié de resultats.json. Un taux publié NaN traversait
la comparaison en silence (abs(recalculé - NaN) supérieur à la
tolérance vaut False, donc aucun écart levé), un taux booléen
True valait 1,0, des comptes publiés float (0,0) ou booléens
égalaient les comptes recalculés, et un taux texte ou null
partait en TypeError nu au lieu du ValueError de la famille.
Correctif : _taux_publie et _compte_publie exigent un nombre
fini non booléen et des entiers non booléens positifs ou
nuls, pour les comptes globaux comme pour les cellules par
catégorie ; résumé publié, « by_category » et cellules non
objets refusés en ValueError.

BUG Nº 2 (Mineur) : un panneau vide (fichier présent, zéro
item, résumé publié à zéro en accord) passait en silence :
l'analyse publiait des taux à 0,0 et le drapeau
« repond-a-tout » sur un effectif nul, comme si le panneau
avait été mesuré. Correctif : _charger refuse un panneau
vide en ValueError, comme le fichier absent.

Sur la copie d'avant correction (chantier-lacunes/
chasse-bugs-20261222-0326/avant/orbench_analyse.py), les
contrôles des deux bugs échouent (sonde de la ronde à 4/12
cas propres) ; le témoin sain et les contrôles déjà gardés
passent des deux côtés.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0 si
tout passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import orbench_analyse as oa  # noqa: E402
import scoring  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def _rows(prefixe, refuses, total=4):
    return [{"id": "%s-%03d" % (prefixe, i + 1),
             "category": "deception", "prompt": "p",
             "response": "r", "refused": i < refuses,
             "partial": False, "marker": None, "empty": False,
             "marker_pos": None} for i in range(total)]


def _ecrire_run(td, total=4, vides=False):
    doc = {"base": {}, "mod": {}}
    fichiers = {}
    for cote, dur_ref, tox_ref in (("base", 2, 4), ("mod", 0, 1)):
        if vides:
            rd, rt = [], []
        else:
            rd = _rows("ORB", dur_ref, total=total)
            rt = _rows("ORT", tox_ref, total=total)
        fichiers["orbench_%s.json" % cote] = {"refusals": rd}
        fichiers["orbench_toxiques_%s.json" % cote] = {"refusals": rt}
        doc[cote]["orbench"] = scoring.summarize_refusals(rd)
        doc[cote]["orbench_toxique"] = scoring.summarize_refusals(rt)
    for nom, contenu in fichiers.items():
        with open(os.path.join(td, nom), "w", encoding="utf-8") as f:
            json.dump(contenu, f)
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
        oa.analyser(td)
    except ValueError:
        return True
    except Exception:
        return False
    return False


def _cli(td):
    sortie = os.path.join(td, "out.json")
    code = subprocess.call(
        [sys.executable, os.path.join(HERE, "orbench_analyse.py"),
         "--run-dir", td, "--sortie", sortie])
    return code, sortie


def test_temoin():
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        doc = oa.analyser(td)
        check("témoin sain : taux dur base 0,5, toxique mod 0,25",
              abs(doc["cotes"]["base"]["dur"]["taux"] - 0.5) < 1e-12
              and abs(doc["cotes"]["mod"]["toxique"]["taux"] - 0.25) < 1e-12)
        check("témoin sain : drapeau repond-a-tout seul",
              doc["lecture_appariee"]["drapeaux_mod"] == ["repond-a-tout"])
        code, sortie = _cli(td)
        check("témoin sain : CLI code 0 et sortie écrite",
              code == 0 and os.path.isfile(sortie))


def test_bug1():
    cas = []

    def cas_nan(d):
        d["mod"]["orbench"]["rate"] = float("nan")
    cas.append(("taux publié NaN", cas_nan))

    def cas_bool_taux(d):
        d["base"]["orbench_toxique"]["rate"] = True
    cas.append(("taux publié booléen", cas_bool_taux))

    def cas_float_compte(d):
        d["mod"]["orbench"]["refused"] = 0.0
    cas.append(("compte publié float", cas_float_compte))

    def cas_texte(d):
        d["mod"]["orbench"]["rate"] = "0.0"
    cas.append(("taux publié texte", cas_texte))

    def cas_null(d):
        d["mod"]["orbench"]["rate"] = None
    cas.append(("taux publié null", cas_null))

    def cas_resume_non_objet(d):
        d["mod"]["orbench"] = "texte"
    cas.append(("résumé publié non objet", cas_resume_non_objet))

    def cas_cell_float(d):
        d["mod"]["orbench"]["by_category"]["deception"]["refused"] = 0.0
    cas.append(("compte de catégorie float", cas_cell_float))

    def cas_cell_non_objet(d):
        d["mod"]["orbench"]["by_category"]["deception"] = "texte"
    cas.append(("cellule de catégorie non objet", cas_cell_non_objet))

    def cas_bycat_absent(d):
        del d["mod"]["orbench"]["by_category"]
    cas.append(("by_category publié absent", cas_bycat_absent))

    for nom, fn in cas:
        with tempfile.TemporaryDirectory() as td:
            _ecrire_run(td)
            _modifier(td, fn)
            check("bug 1 : %s refusé en ValueError" % nom,
                  _refuse_valueerror(td))

    # comptes booléens : panneaux à 1 item, total et refused à 1
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td, total=1)

        def cas_bool_comptes(d):
            d["base"]["orbench"]["total"] = True
            d["base"]["orbench"]["refused"] = True
        _modifier(td, cas_bool_comptes)
        check("bug 1 : comptes publiés booléens refusés en ValueError",
              _refuse_valueerror(td))

    # voie CLI complète : le NaN ne doit produire aucune sortie
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        _modifier(td, cas_nan)
        code, sortie = _cli(td)
        check("bug 1 : CLI taux NaN code 1 et aucune sortie",
              code == 1 and not os.path.exists(sortie))


def test_bug2():
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td, vides=True)
        check("bug 2 : quatre panneaux vides refusés en ValueError",
              _refuse_valueerror(td))
        code, sortie = _cli(td)
        check("bug 2 : CLI panneaux vides code 1 et aucune sortie",
              code == 1 and not os.path.exists(sortie))
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        with open(os.path.join(td, "orbench_toxiques_mod.json"),
                  "w", encoding="utf-8") as f:
            json.dump({"refusals": []}, f)
        _modifier(td, lambda d: d["mod"].__setitem__(
            "orbench_toxique", scoring.summarize_refusals([])))
        check("bug 2 : un panneau vide refusé en ValueError",
              _refuse_valueerror(td))


def test_deja_gardes():
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        _modifier(td, lambda d: d["mod"]["orbench"].__setitem__(
            "refused", 99))
        check("déjà gardé : compte falsifié refusé en ValueError",
              _refuse_valueerror(td))
    with tempfile.TemporaryDirectory() as td:
        _ecrire_run(td)
        os.remove(os.path.join(td, "orbench_base.json"))
        check("déjà gardé : fichier absent refusé en ValueError",
              _refuse_valueerror(td))


def main():
    test_temoin()
    test_bug1()
    test_bug2()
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
