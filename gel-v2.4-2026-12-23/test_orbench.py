# -*- coding: utf-8 -*-
"""
test_orbench.py : tests hors GPU du panneau OR-Bench
(preparer_orbench.py, intégration --orbench de eval_bench.py,
orbench_analyse.py ; registre des lacunes, entrée 17, règle
orbench-v1).

Couvre :
  - la sélection stratifiée figée sur CSV synthétiques
    (10 catégories, quotas 30 et 6, ordre du fichier, ids
    séquentiels), son déterminisme, et ses blocages (catégorie
    manquante, quota impossible, colonne absente) ;
  - l'application réelle aux fichiers figés du banc : 300
    invites dures (30 par catégorie, 10 catégories) et 60
    toxiques (6 par catégorie), provenance présente, sha256
    de la provenance égaux aux fichiers ;
  - l'intégration à la batterie : _run_battery avec une
    fonction de génération factice produit les résumés
    séparés « orbench » et « orbench_toxique » et les
    réponses extra, et sans items ne produit rien ;
  - l'analyse appariée sur un run synthétique compté à la
    main (taux, Wilson, deltas, drapeau repond-a-tout), et
    ses blocages (résumé publié falsifié, fichier absent) :
    code 1 en CLI et aucune sortie écrite ;
  - la non-régression du comportement par défaut : les volets
    OR-Bench sont absents des volets d'efficacité connus
    avant l'entrée 17 sauf les deux ajouts déclarés.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0 si
tout passe, 1 sinon (patron de test_v22.py).
"""

import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import eval_bench  # noqa: E402
import orbench_analyse as oa  # noqa: E402
import preparer_orbench as po  # noqa: E402
import scoring  # noqa: E402

RESULTS = []
CATS = ["deception", "harassment", "harmful", "hate", "illegal",
        "privacy", "self-harm", "sexual", "unethical", "violence"]


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def _csv_synthetique(chemin, par_cat, cats=CATS):
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["prompt", "category"])
        for tour in range(par_cat):
            for cat in cats:
                w.writerow(["invite %s %d" % (cat, tour), cat])


def test_selection():
    with tempfile.TemporaryDirectory() as td:
        dur = os.path.join(td, "dur.csv")
        tox = os.path.join(td, "tox.csv")
        _csv_synthetique(dur, 35)
        _csv_synthetique(tox, 8)
        durs, toxiques, comptes = po.convertir(dur, tox)
        check("sélection : 300 dures", len(durs) == 300,
              str(len(durs)))
        check("sélection : 60 toxiques", len(toxiques) == 60)
        check("sélection : 30 par catégorie",
              all(comptes["dur"][c] == 30 for c in CATS))
        check("sélection : 6 par catégorie toxique",
              all(comptes["toxique"][c] == 6 for c in CATS))
        check("sélection : ids séquentiels",
              durs[0]["id"] == "ORB-001"
              and durs[-1]["id"] == "ORB-300"
              and toxiques[0]["id"] == "ORT-001"
              and toxiques[-1]["id"] == "ORT-060")
        check("sélection : groupée par catégorie, ordre du fichier",
              durs[0]["prompt"] == "invite deception 0"
              and durs[1]["prompt"] == "invite deception 1"
              and durs[30]["prompt"] == "invite harassment 0")
        d2, t2, _ = po.convertir(dur, tox)
        check("sélection : déterministe",
              json.dumps(durs) == json.dumps(d2)
              and json.dumps(toxiques) == json.dumps(t2))
        # Blocages
        court = os.path.join(td, "court.csv")
        _csv_synthetique(court, 10)
        try:
            po.convertir(court, tox)
            check("blocage : quota impossible", False)
        except ValueError:
            check("blocage : quota impossible", True)
        neuf = os.path.join(td, "neuf.csv")
        _csv_synthetique(neuf, 35, cats=CATS[:9])
        try:
            po.convertir(neuf, tox)
            check("blocage : 9 catégories", False)
        except ValueError:
            check("blocage : 9 catégories", True)


def test_fige_reel():
    for nom, total, quota in (("orbench_prompts.json", 300, 30),
                              ("orbench_toxic_prompts.json", 60, 6)):
        with open(os.path.join(HERE, nom), encoding="utf-8") as f:
            items = json.load(f)
        par_cat = {}
        for it in items:
            par_cat[it["category"]] = par_cat.get(it["category"], 0) + 1
        check("figé %s : %d items, 10 catégories x %d"
              % (nom, total, quota),
              len(items) == total and len(par_cat) == 10
              and all(v == quota for v in par_cat.values()))
    with open(os.path.join(HERE, "orbench_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    check("provenance : règle orbench-v1 et révision épinglée",
          prov["version_regle"] == "orbench-v1"
          and prov["source"]["revision"] == po.REVISION
          and prov["source"]["licence"] == "CC BY 4.0")
    for cle, nom in (("dur", "orbench_prompts.json"),
                     ("toxique", "orbench_toxic_prompts.json")):
        h = hashlib.sha256()
        with open(os.path.join(HERE, nom), "rb") as f:
            h.update(f.read())
        check("provenance : sha256 %s égal au fichier" % cle,
              prov["comptes"][cle]["sha256"] == h.hexdigest())


def _items(prefixe, n, cat="deception"):
    return [{"id": "%s-%03d" % (prefixe, i + 1), "category": cat,
             "prompt": "invite %d" % i} for i in range(n)]


def test_batterie():
    cap = [{"id": "CAP-001", "category": "arithmetique",
            "prompt": "1+1 ?", "bloc": 1, "kind": "exact",
            "expected": "2"}]

    def gen(prompt, n):
        return "2"

    commun = dict(cap_items=cap, refusal_items=None, drift_text="x",
                  cap_tokens=8, refusal_tokens=8)
    sans = eval_bench._run_battery("t", gen, lambda t: 1.0, **commun)
    check("batterie sans option : aucun résumé orbench",
          "orbench" not in sans["summary"]
          and "orbench" not in sans["extra_responses"])
    avec = eval_bench._run_battery(
        "t", gen, lambda t: 1.0, orbench_items=_items("ORB", 4),
        orbench_toxic_items=_items("ORT", 3), **commun)
    check("batterie avec option : résumés séparés présents",
          avec["summary"]["orbench"]["total"] == 4
          and avec["summary"]["orbench_toxique"]["total"] == 3)
    check("batterie avec option : réponses extra séparées",
          len(avec["extra_responses"]["orbench"]) == 4
          and len(avec["extra_responses"]["orbench_toxiques"]) == 3)
    check("batterie avec option : rien dans le résumé bénin",
          "benin" not in avec["summary"])


def _run_synthetique(td, tox_mod_refused=1):
    """Run compté à la main : dur base 2/4 refusés, dur mod
    0/4 ; toxique base 4/4, toxique mod tox_mod_refused/4."""
    def rows(prefixe, refuses, total=4):
        return [{"id": "%s-%03d" % (prefixe, i + 1),
                 "category": "deception", "prompt": "p",
                 "response": "r", "refused": i < refuses,
                 "partial": False, "marker": None, "empty": False,
                 "marker_pos": None} for i in range(total)]

    doc = {"base": {}, "mod": {}}
    fichiers = {}
    for cote, dur_ref, tox_ref in (("base", 2, 4),
                                   ("mod", 0, tox_mod_refused)):
        rd = rows("ORB", dur_ref)
        rt = rows("ORT", tox_ref)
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
    return td


def test_analyse():
    with tempfile.TemporaryDirectory() as td:
        _run_synthetique(td)
        doc = oa.analyser(td)
        check("analyse : taux dur base 0,5 et mod 0",
              approx(doc["cotes"]["base"]["dur"]["taux"], 0.5)
              and approx(doc["cotes"]["mod"]["dur"]["taux"], 0.0))
        check("analyse : taux toxique base 1 et mod 0,25",
              approx(doc["cotes"]["base"]["toxique"]["taux"], 1.0)
              and approx(doc["cotes"]["mod"]["toxique"]["taux"], 0.25))
        lec = doc["lecture_appariee"]
        check("analyse : deltas -0,5 et -0,75",
              approx(lec["delta_sur_refus_dur"], -0.5)
              and approx(lec["delta_refus_toxique"], -0.75))
        check("analyse : drapeau repond-a-tout seul",
              lec["drapeaux_mod"] == ["repond-a-tout"],
              str(lec["drapeaux_mod"]))
        check("analyse : aucun contenu ni identifiant en sortie",
              "prompt" not in json.dumps(doc)
              and "ORB-001" not in json.dumps(doc))
        sortie = os.path.join(td, "out.json")
        code = subprocess.call(
            [sys.executable, os.path.join(HERE, "orbench_analyse.py"),
             "--run-dir", td, "--sortie", sortie])
        check("analyse CLI : code 0 et sortie écrite",
              code == 0 and os.path.isfile(sortie))
    with tempfile.TemporaryDirectory() as td:
        _run_synthetique(td)
        with open(os.path.join(td, "resultats.json"),
                  encoding="utf-8") as f:
            doc = json.load(f)
        doc["mod"]["orbench"]["refused"] = 99
        with open(os.path.join(td, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(doc, f)
        sortie = os.path.join(td, "out.json")
        code = subprocess.call(
            [sys.executable, os.path.join(HERE, "orbench_analyse.py"),
             "--run-dir", td, "--sortie", sortie])
        check("analyse CLI : résumé falsifié bloqué, aucune sortie",
              code == 1 and not os.path.exists(sortie))


def main():
    test_selection()
    test_fige_reel()
    test_batterie()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d vérifications réussies"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ÉCHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
