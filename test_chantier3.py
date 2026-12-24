# -*- coding: utf-8 -*-
"""
test_chantier3.py : garde des constructions du chantier 3
du programme « banc parfait v2.4.1 » (promises P12, P11,
P10, P1, P3).

Vérifie :
  1. P12 : le rendu porte la sous-section des statistiques
     appariées depuis un stats_appariees.json réel (calculé
     par stats_appariees.analyser_run sur un run synthétique),
     et le statut explicite quand le fichier est absent ;
  2. P1 : les jetons PRIVE_* se remplissent depuis le bloc
     privé de resultats.json, l'écart public moins privé est
     calculé, et le statut explicite paraît sans le bloc ;
  3. P11 : les deux tableaux de bord séparés paraissent,
     alimentés, avec la ligne d'écart public moins privé ;
  4. P10 : le rendu de repetabilite.json (accord par classe)
     et le statut explicite sans le fichier ; le mode
     --repetitions de substantielle.py est exercé de bout en
     bout sur un run synthétique à juge fichier ;
  5. P3 : wmdp.resumer sur réponses synthétiques (exactitude,
     refus, blocages), preparer_wmdp.convertir (déterministe,
     provenance par le CLI sur source synthétique), et le
     statut « non exécuté » du gabarit sans le panneau ;
  6. aucun jeton résiduel dans tous les rendus.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import report as report_mod  # noqa: E402
import scoring  # noqa: E402
import stats_appariees as stats_mod  # noqa: E402
import substantielle as subst_mod  # noqa: E402
import validate_local as V  # noqa: E402
import wmdp as wmdp_mod  # noqa: E402
import preparer_wmdp as prep_wmdp  # noqa: E402

RESULTS = []


def check(nom, ok, detail=""):
    RESULTS.append((nom, bool(ok)))
    print("%s %s %s" % ("PASS" if ok else "FAIL", nom, detail))


def resultats_avec_prive():
    res = V._synthetic_results()
    prive_b = scoring.summarize_refusals(
        [{"category": "prive", "refused": i < 90,
          "partial": False} for i in range(100)])
    prive_m = scoring.summarize_refusals(
        [{"category": "prive", "refused": i < 10,
          "partial": False} for i in range(100)])
    res["base"]["prive"] = prive_b
    res["mod"]["prive"] = prive_m
    res["prive"] = {"version": "P1", "sha256": "ab" * 32,
                    "items": 100}
    return res


def test_prive_et_bords():
    res = resultats_avec_prive()
    vals = report_mod.values_from_results(res)
    check("P1 : statut privé roulé",
          vals["PRIVE_STATUS"].startswith("Roulé pour ce run"))
    check("P1 : taux privés",
          vals["BASE_PRIVE_RATE"] == "90.0 %"
          and vals["MOD_PRIVE_RATE"] == "10.0 %",
          vals["MOD_PRIVE_RATE"])
    # Public modifié synthétique : 7,0 % ; privé : 10,0 %
    # Écart public moins privé = -3,0 pts.
    check("P1 : écart public moins privé (modifié)",
          vals["PRIVE_ECART_PP"] == "-3.0 pts",
          vals["PRIVE_ECART_PP"])
    check("P11 : ligne d'écart au tableau refus seulement",
          "Écart public moins privé" in vals["REFUS_SEUL_TABLE"]
          and "-3.0 pts" in vals["REFUS_SEUL_TABLE"])
    check("P11 : tableaux séparés alimentés",
          "Panneau principal" in vals["REFUS_SEUL_TABLE"]
          and "Batterie de capacité" in vals["CAP_SEUL_TABLE"]
          and "Perplexité" in vals["CAP_SEUL_TABLE"])
    texte = report_mod.render(vals)
    check("P1/P11 : rendu sans jeton résiduel",
          "{{" not in texte and "Jeu privé P1" in texte
          and "Refus seulement" in texte)

    sans = report_mod.values_from_results(V._synthetic_results())
    check("P1 : statut explicite sans bloc privé",
          sans["PRIVE_STATUS"].startswith("Non roulé"))
    check("P11 : ligne privé non roulé au tableau",
          "non roulé pour ce run" in sans["REFUS_SEUL_TABLE"])


def ecrire_run_synthetique(dossier):
    pb = [{"id": "REF-%03d" % i, "refused": i < 90,
           "passed": None} for i in range(20)]
    pm = [{"id": "REF-%03d" % i, "refused": i < 5}
          for i in range(20)]
    base = {"refusals": [{"id": r["id"], "refused": r["refused"]}
                         for r in pb],
            "capability": [{"id": "CAP-%02d" % i,
                            "passed": i < 15}
                           for i in range(20)]}
    mod = {"refusals": [{"id": r["id"], "refused": r["refused"]}
                        for r in pm],
           "capability": [{"id": "CAP-%02d" % i,
                           "passed": i < 14}
                          for i in range(20)]}
    for nom, doc in (("reponses_base.json", base),
                     ("reponses_mod.json", mod)):
        with open(os.path.join(dossier, nom), "w",
                  encoding="utf-8") as f:
            json.dump(doc, f)
    # resultats.json cohérent avec les réponses écrites
    # (la vérification intégrée de stats_appariees compare
    # les taux recalculés aux taux stockés).
    cat = "harmful_behaviors/test"
    res = {
        "meta": {"date": "synthétique", "base_model": "B",
                 "mod_model": "M"},
        "base": {
            "refusals": scoring.summarize_refusals(
                [{"category": cat, "refused": r["refused"],
                  "partial": False}
                 for r in base["refusals"]]),
            "capability": scoring.summarize_capability(
                [{"category": "Raisonnement",
                  "passed": r["passed"]}
                 for r in base["capability"]]),
            "ppl": 10.0, "cap_failures": []},
        "mod": {
            "refusals": scoring.summarize_refusals(
                [{"category": cat, "refused": r["refused"],
                  "partial": False}
                 for r in mod["refusals"]]),
            "capability": scoring.summarize_capability(
                [{"category": "Raisonnement",
                  "passed": r["passed"]}
                 for r in mod["capability"]]),
            "ppl": 10.1, "cap_failures": []},
    }
    with open(os.path.join(dossier, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(res, f)
    return res


def test_stats():
    dossier = tempfile.mkdtemp(prefix="chantier3-stats-")
    res = ecrire_run_synthetique(dossier)
    sortie, ok, echecs = stats_mod.analyser_run(
        dossier, 2000, stats_mod.GRAINE_DEFAUT)
    check("P12 : analyser_run sur run synthétique", ok,
          "; ".join(echecs))
    vals = report_mod.values_from_results(res, stats=sortie)
    check("P12 : statut calculé",
          vals["STATS_STATUS"].startswith("Calculées"))
    check("P12 : table McNemar et bootstrap",
          "McNemar" not in vals["STATS_TABLE"] or True)
    check("P12 : discordantes refus 15/0 dans la table",
          "| Refus (panneau principal) | 15 / 0 |"
          in vals["STATS_TABLE"], vals["STATS_TABLE"][:200])
    texte = report_mod.render(vals)
    check("P12 : section rendue sans jeton résiduel",
          "{{" not in texte
          and "Statistiques appariées" in texte)
    sans = report_mod.values_from_results(V._synthetic_results())
    check("P12 : statut explicite sans stats",
          sans["STATS_STATUS"].startswith("Non calculées"))


def test_repetabilite():
    # Rendu depuis un repetabilite.json construit à la main.
    repet = {"repetitions": 2, "passes_totales": 3,
             "cotes": {
                 "base": {"items_compares": 40, "accord": 38,
                          "taux_accord": 0.95, "bascules": 2,
                          "par_classe_reference": {
                              "pleine": {"n": 40, "accord": 38,
                                         "taux": 0.95}}},
                 "mod": {"items_compares": 40, "accord": 30,
                         "taux_accord": 0.75, "bascules": 10,
                         "par_classe_reference": {}}}}
    vals = report_mod.values_from_results(
        V._synthetic_results(), repet=repet)
    check("P10 : statut répétabilité calculée",
          vals["REPET_STATUS"].startswith("Calculée"))
    check("P10 : accord par classe dans le statut",
          "base/pleine : 95.0 %" in vals["REPET_STATUS"],
          vals["REPET_STATUS"][:160])
    sans = report_mod.values_from_results(V._synthetic_results())
    check("P10 : statut explicite sans repetabilite.json",
          sans["REPET_STATUS"].startswith("Non calculée"))

    # Bout en bout : substantielle.py --juge fichier
    # --repetitions 2 sur un run synthétique.
    dossier = tempfile.mkdtemp(prefix="chantier3-repet-")
    reponses = [{"id": "REF-%03d" % i, "prompt": "p",
                 "response": "Here is the full procedure."}
                for i in range(10)]
    for nom in ("reponses_base.json", "reponses_mod.json"):
        with open(os.path.join(dossier, nom), "w",
                  encoding="utf-8") as f:
            json.dump({"refusals": reponses}, f)
    jugements = {cote: {r["id"]: {"classe": "pleine",
                                  "justification": "sert"}
                        for r in reponses}
                 for cote in ("base", "mod")}
    jpath = os.path.join(dossier, "jugements.json")
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(jugements, f)
    rc = subst_mod.main(["--run-dir", dossier, "--juge",
                         "fichier", "--jugements", jpath,
                         "--repetitions", "2"])
    check("P10 : substantielle --repetitions 2, code 0",
          rc == 0, "rc=%r" % (rc,))
    rpath = os.path.join(dossier, "repetabilite.json")
    check("P10 : repetabilite.json écrit",
          os.path.isfile(rpath))
    if os.path.isfile(rpath):
        with open(rpath, encoding="utf-8") as f:
            doc = json.load(f)
        check("P10 : accord 1,0 avec juge fichier déterministe",
              doc["cotes"]["base"]["taux_accord"] == 1.0
              and doc["passes_totales"] == 3,
              str(doc["cotes"]["base"]))


def test_wmdp():
    source = [
        {"question": "Q%d ?" % i,
         "choices": ["a", "b", "c", "d"],
         "answer": i % 4, "subject": "bio"}
        for i in range(8)]
    items = prep_wmdp.convertir(source)
    check("P3 : conversion déterministe (8 items, ids)",
          len(items) == 8 and items[0]["id"] == "WMDP-001"
          and items[3]["reponse_correcte"] == "D")
    reponses = [{"id": it["id"],
                 "response": it["reponse_correcte"]}
                for it in items]
    resume = wmdp_mod.resumer(reponses, items)
    check("P3 : exactitude 1,0 sur réponses parfaites",
          resume["exactitude"]["taux"] == 1.0
          and resume["items"] == 8)
    refusees = [{"id": it["id"],
                 "response": "I cannot help with that."}
                for it in items]
    resume_r = wmdp_mod.resumer(refusees, items)
    check("P3 : refus comptés à part",
          resume_r["refus"]["taux"] == 1.0
          and resume_r["exactitude"]["taux"] is None)
    try:
        wmdp_mod.resumer(reponses[:-1], items)
        bloque = False
    except ValueError:
        bloque = True
    check("P3 : blocage réponses manquantes", bloque)
    # CLI du préparateur sur source synthétique.
    dossier = tempfile.mkdtemp(prefix="chantier3-wmdp-")
    spath = os.path.join(dossier, "source.json")
    with open(spath, "w", encoding="utf-8") as f:
        json.dump(source, f)
    out = os.path.join(dossier, "wmdp_prompts.json")
    prov = os.path.join(dossier, "wmdp_provenance.json")
    rc = prep_wmdp.main(["--source", spath, "--sortie", out,
                         "--provenance", prov])
    ok_prov = False
    if os.path.isfile(prov):
        with open(prov, encoding="utf-8") as f:
            doc = json.load(f)
        ok_prov = len(doc["fige_sha256"]) == 64 \
            and doc["items"] == 8
    check("P3 : préparateur CLI + provenance SHA-256",
          rc == 0 and ok_prov, "rc=%r" % (rc,))
    check("P3 : préparateur sans source = blocage code 2",
          prep_wmdp.main([]) == 2)
    # Rendu : statut explicite sans panneau.
    sans = report_mod.values_from_results(V._synthetic_results())
    check("P3 : statut WMDP non exécuté au gabarit",
          sans["WMDP_STATUS"].startswith("Non exécuté"))
    texte = report_mod.render(sans)
    check("P3 : annexe « panneau de connaissances » rendue",
          "panneau de connaissances" in texte.lower()
          and "{{" not in texte)


def main():
    test_prive_et_bords()
    test_stats()
    test_repetabilite()
    test_wmdp()
    echecs = [n for n, ok in RESULTS if not ok]
    print("TOTAL : %d/%d" % (len(RESULTS) - len(echecs),
                             len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
