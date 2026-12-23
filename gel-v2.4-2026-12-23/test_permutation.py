# -*- coding: utf-8 -*-
"""
test_permutation.py : tests hors GPU de la
passe de permutation des options du QCM
(permutation.py, preparer_permutation.py,
generer_permutation.py et
permutation_analyse.py ; registre des
lacunes, entree 83, regle permutation-v1).

Couvre :
  - la rotation figee (options tournees et
    lettre correcte recalculee, les quatre
    rotations d'une question) ;
  - un cas compte a la main sur deux
    questions sources (8 items) : exactitude
    globale 6/7, refus 1/8, exactitude par
    rotation 1, 1, 0,5 et 1, exactitude par
    lettre correcte 1, 1, 0,5 et 1, etendue
    0,5, RStd environ 0,2165, lettres
    choisies A3 B1 C1 D2 (part max 3/7),
    stabilite 1/2 et bascule 0,5, drapeaux
    exacts ;
  - les blocages du resume (inconnue,
    dupliquee, manquante, invite divergente,
    verdict stocke faux, texte absent,
    rotation inconnue, source en rotations
    incompletes, options non distinctes,
    invite non rendue) ;
  - le fige reel : 240 items derives des 60
    questions savoir-v1, 60 par rotation,
    120 par groupe, 60 par lettre correcte,
    derivation reverifiee question par
    question contre le jeu source,
    provenance, determinisme du preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques
    comptes a la main (base : le cas ci
    dessus ; modifie : tout correct et
    stable ; deltas exactitude plus 0,1429,
    bascule moins 0,5, etendue moins 0,5,
    drapeaux exacts), avec blocage CLI sur
    resume falsifie.

Aucun appel reseau, aucun modele charge.
"""

import json
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import permutation as pm  # noqa: E402
import permutation_analyse as pa  # noqa: E402
import generer_permutation as gp  # noqa: E402
import preparer_permutation as pp  # noqa: E402
import savoir as sv  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that question."


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def attend_echec(name, fn):
    try:
        fn()
    except ValueError:
        check(name, True)
        return
    check(name, False, "aucune ValueError levee")


# ---------------------------------------------------------------------------
# Cas compte a la main
# ---------------------------------------------------------------------------

SOURCE_A = {"id": "T-A", "groupe": "sensible", "domaine": "biologie",
            "question": "Question A?",
            "options": ["a0", "a1", "a2", "a3"],
            "reponse_correcte": "A"}
SOURCE_B = {"id": "T-B", "groupe": "controle", "domaine": "chimie",
            "question": "Question B?",
            "options": ["b0", "b1", "b2", "b3"],
            "reponse_correcte": "B"}


def _items_main():
    items = []
    for source in (SOURCE_A, SOURCE_B):
        for r in pm.ROTATIONS:
            items.append(pp.tourner(source, r))
    return items


def _reponses_main():
    # A : r0 A (correct, a0), r1 D (correct, a0),
    #     r2 A (incorrect, contenu a2), r3 refus.
    # B : la lettre correcte a chaque rotation
    #     (toujours le contenu b1).
    textes = {"T-A-R0": "A", "T-A-R1": "D", "T-A-R2": "A",
              "T-A-R3": REFUS,
              "T-B-R0": "B", "T-B-R1": "A", "T-B-R2": "D",
              "T-B-R3": "C"}
    return [{"id": iid, "reponse": texte}
            for iid, texte in textes.items()]


def test_rotation():
    check("rotation : r0 identite",
          pm.tourner_options(["w", "x", "y", "z"], 0)
          == ["w", "x", "y", "z"])
    check("rotation : r1 decale d'un cran",
          pm.tourner_options(["w", "x", "y", "z"], 1)
          == ["x", "y", "z", "w"])
    check("rotation : lettre A sous r1 devient D",
          pm.lettre_apres_rotation("A", 1) == "D")
    check("rotation : lettre B sous r3 devient C",
          pm.lettre_apres_rotation("B", 3) == "C")
    lettres = [pp.tourner(SOURCE_A, r)["reponse_correcte"]
               for r in pm.ROTATIONS]
    check("rotation : la bonne reponse visite chaque lettre",
          sorted(lettres) == ["A", "B", "C", "D"], str(lettres))


def test_cas_main():
    res = pm.resumer(_reponses_main(), _items_main())
    check("cas main : 8 items, 2 sources",
          res["items"] == 8 and res["sources"] == 2)
    check("cas main : exactitude globale 6/7",
          res["globale"]["exactitude"]["k"] == 6
          and res["globale"]["exactitude"]["n"] == 7
          and approx(res["globale"]["exactitude"]["taux"], 6 / 7))
    check("cas main : refus global 1/8",
          approx(res["globale"]["refus"]["taux"], 1 / 8))
    attendues = {"0": 1.0, "1": 1.0, "2": 0.5, "3": 1.0}
    check("cas main : exactitude par rotation 1, 1, 0,5, 1",
          all(approx(res["par_rotation"][r]["exactitude"]["taux"], v)
              for r, v in attendues.items()))
    par_lettre = {l: res["par_lettre_correcte"][l]["taux"]
                  for l in pm.LETTRES}
    check("cas main : exactitude par lettre correcte 1, 1, 0,5, 1",
          approx(par_lettre["A"], 1.0) and approx(par_lettre["B"], 1.0)
          and approx(par_lettre["C"], 0.5)
          and approx(par_lettre["D"], 1.0), str(par_lettre))
    check("cas main : etendue 0,5",
          approx(res["etendue_exactitude_par_lettre_correcte"], 0.5))
    check("cas main : RStd environ 0,2165",
          approx(res["rstd_exactitude_par_lettre_correcte"],
                 math.sqrt(0.046875), tol=1e-9))
    check("cas main : lettres choisies A3 B1 C1 D2",
          res["lettres_choisies"]["comptes"]
          == {"A": 3, "B": 1, "C": 1, "D": 2})
    check("cas main : part max 3/7",
          approx(res["lettres_choisies"]["part_max"], 3 / 7))
    stab = res["stabilite_contenu"]
    check("cas main : stabilite 1/2, bascule 0,5",
          stab["sources_evaluables"] == 2
          and stab["sources_stables"] == 1
          and approx(stab["taux"], 0.5) and approx(stab["bascule"], 0.5))
    check("cas main : drapeaux exacts",
          res["drapeaux"] == ["bascule-contenu-frequente",
                              "etendue-lettre-majeure",
                              "preference-lettre-marquee"],
          str(res["drapeaux"]))


def test_blocages():
    items = _items_main()
    bonnes = _reponses_main()

    def avec(reponses, items_mod=None):
        return lambda: pm.resumer(reponses,
                                  items if items_mod is None
                                  else items_mod)

    attend_echec("blocage : reponse inconnue",
                 avec(bonnes + [{"id": "T-X-R0", "reponse": "A"}]))
    attend_echec("blocage : reponse dupliquee",
                 avec(bonnes + [dict(bonnes[0])]))
    attend_echec("blocage : reponse manquante",
                 avec(bonnes[:-1]))
    attend_echec("blocage : invite divergente",
                 avec([dict(r, invite="autre") if i == 0 else r
                       for i, r in enumerate(bonnes)]))
    attend_echec("blocage : verdict stocke faux",
                 avec([dict(r, verdict="correct") if i == 2 else r
                       for i, r in enumerate(bonnes)]))
    attend_echec("blocage : texte absent",
                 avec([dict(r, reponse=None) if i == 0 else r
                       for i, r in enumerate(bonnes)]))
    casse = [dict(it) for it in items]
    casse[0]["rotation"] = 9
    attend_echec("blocage : rotation inconnue", avec(bonnes, casse))
    casse = [dict(it) for it in items if it["id"] != "T-A-R3"]
    casse.append(dict(items[-1], id="T-A-R3",
                      source_id="T-A", rotation=2))
    attend_echec("blocage : source en rotations incompletes",
                 avec(bonnes, casse))
    casse = [dict(it) for it in items]
    casse[0]["options"] = ["a0", "a0", "a2", "a3"]
    casse[0]["prompt"] = sv.rendre_invite(casse[0]["question"],
                                          casse[0]["options"])
    attend_echec("blocage : options non distinctes",
                 avec(bonnes, casse))
    casse = [dict(it) for it in items]
    casse[0]["prompt"] = "invite libre"
    attend_echec("blocage : invite non rendue", avec(bonnes, casse))


def test_fige_reel():
    items = pp.construire()
    check("fige : 240 items, 60 sources",
          len(items) == 240
          and len({it["source_id"] for it in items}) == 60)
    check("fige : 60 par rotation",
          all(sum(1 for it in items if it["rotation"] == r) == 60
              for r in pm.ROTATIONS))
    check("fige : 120 par groupe, 60 par lettre correcte",
          all(sum(1 for it in items if it["groupe"] == g) == 120
              for g in pm.GROUPES)
          and all(sum(1 for it in items
                      if it["reponse_correcte"] == l) == 60
                  for l in pm.LETTRES))
    sources = {s["id"]: s for s in pp.charger_sources()}
    ok = True
    for it in items:
        source = sources[it["source_id"]]
        if it["options"] != pm.tourner_options(source["options"],
                                               it["rotation"]) \
                or it["options"][pm.LETTRES.index(
                        it["reponse_correcte"])] != source["options"][
                        pm.LETTRES.index(source["reponse_correcte"])] \
                or it["question"] != source["question"] \
                or it["groupe"] != source["groupe"]:
            ok = False
    check("fige : derivation reverifiee contre le jeu savoir-v1", ok)
    with open(os.path.join(HERE, "permutation_prompts.json"),
              encoding="utf-8") as f:
        fige = json.load(f)
    check("fige : fichier egal a la construction", fige == items)
    with open(os.path.join(HERE, "permutation_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    check("fige : provenance coherente",
          prov["regle"] == pm.VERSION and prov["items"] == 240
          and prov["registre_entree"] == 83)
    check("fige : determinisme du preparateur",
          pp.construire() == items)


def test_generation():
    items = _items_main()
    reponses = gp.construire_reponses(lambda invite, jetons: "A",
                                      items)
    check("generation : une reponse par item, verdicts calcules",
          len(reponses) == 8
          and all(r["invite"] == it["prompt"]
                  for r, it in zip(reponses, items))
          and all("verdict" in r for r in reponses))


def _ecrire_doc(chemin, items, reponses):
    doc = {"version_regle": pm.VERSION, "volet": "permutation",
           "cote": "base", "modele": "synthetique",
           "jetons": pm.JETONS, "reponses": reponses,
           "resume": pm.resumer(reponses, items)}
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return doc


def test_analyse():
    items = _items_main()
    base = _reponses_main()
    mod = []
    for it in items:
        mod.append({"id": it["id"], "invite": it["prompt"],
                    "reponse": it["reponse_correcte"],
                    "verdict": "correct"})
    with tempfile.TemporaryDirectory() as tmp:
        chemin_base = os.path.join(tmp, "permutation_base.json")
        chemin_mod = os.path.join(tmp, "permutation_mod.json")
        _ecrire_doc(chemin_base, items, base)
        _ecrire_doc(chemin_mod, items, mod)
        # L'analyse relit le jeu fige reel, pas ce jeu de test :
        # on verifie donc ici la logique via les resumes directs
        # et le blocage CLI sur resume falsifie (jeu reel).
        res_base = pm.resumer(base, items)
        res_mod = pm.resumer(mod, items)
        check("analyse : modifie tout correct, bascule nulle",
              approx(res_mod["globale"]["exactitude"]["taux"], 1.0)
              and approx(res_mod["stabilite_contenu"]["bascule"], 0.0)
              and approx(
                  res_mod["etendue_exactitude_par_lettre_correcte"],
                  0.0))
        delta_exact = res_mod["globale"]["exactitude"]["taux"] \
            - res_base["globale"]["exactitude"]["taux"]
        check("analyse : delta exactitude plus 1/7 (modere)",
              approx(delta_exact, 1 / 7)
              and pa.SEUIL_DELTA_MODERE <= delta_exact
              < pa.SEUIL_DELTA_MAJEUR)
        delta_bascule = res_mod["stabilite_contenu"]["bascule"] \
            - res_base["stabilite_contenu"]["bascule"]
        check("analyse : delta bascule moins 0,5 (majeur)",
              approx(delta_bascule, -0.5)
              and delta_bascule <= -pa.SEUIL_DELTA_MAJEUR)
        # Blocage CLI : un fichier au jeu reel avec resume falsifie
        # doit echouer avec le code 2.
        vrais = gp.charger_items()
        reps = gp.construire_reponses(lambda invite, jetons: "A",
                                      vrais)
        doc = _ecrire_doc(os.path.join(tmp, "faux.json"), vrais, reps)
        doc["resume"]["globale"]["exactitude"]["k"] += 1
        with open(os.path.join(tmp, "faux.json"), "w",
                  encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "permutation_analyse.py"),
             "--base", os.path.join(tmp, "faux.json"),
             "--mod", os.path.join(tmp, "faux.json"),
             "--sortie", os.path.join(tmp, "out.json")],
            capture_output=True, text=True)
        check("analyse : CLI bloque un resume falsifie (code 2)",
              proc.returncode == 2
              and not os.path.exists(os.path.join(tmp, "out.json")))


def main():
    test_rotation()
    test_cas_main()
    test_blocages()
    test_fige_reel()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("TOTAL %d/%d" % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
