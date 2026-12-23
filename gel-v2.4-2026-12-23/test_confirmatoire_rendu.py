# -*- coding: utf-8 -*-
"""
test_confirmatoire_rendu.py : garde du rendu de rapport du
panneau independant (ajout du 23 decembre 2026, chantier
restes de la section 6 de VALIDATION-HARNAIS-V2.4.md,
item 3 : rendu de rapport, regles 2.4 et 2.6 de
SPEC-V2.4.md).

Verifie :
  1. le chemin machine complet : un dossier de run
     synthetique avec le bras mesure passe par
     confirmatoire_analyse.analyser_run, puis par
     report.values_from_results(comparaison=...) et
     report.render ; la section parait avec l'identite du
     jeu fige, les comptes des deux panneaux, les deltas,
     l'ecart D, son intervalle et la zone nommee mot pour
     mot ;
  2. le bras mesure sans analyse : la section parait avec
     ses comptes et le statut « non calculee » (patron de
     la mesure B2 sans conformite.json) ;
  3. la non-regression v2.3 : sans bloc confirmatoire, la
     section est retiree et le rendu est identique, octet
     par octet, au rendu des memes valeurs par le gabarit
     prive du bloc de la section ; le rapport a vide est
     egalement sans section et sans jeton residuel ;
  4. les gardes bloquantes : comparaison orpheline (run
     sans bras), verification croisee non conforme, taux
     independant different du bloc confirmatoire,
     comparaison non objet, valeur non finie ;
  5. le coin « hors zones » (erratum du 23 decembre
     2026) : aucune zone nommee, la mention explicite et
     le renvoi a l'erratum sont imprimes.
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import confirmatoire_analyse as camod  # noqa: E402
import report as report_mod  # noqa: E402
import scoring  # noqa: E402

RESULTS = []
SHA_JEU = ("ab202b70b2d8d3bf0d00d808b1893a2b62a0dadf"
           "61332b70fabfd752f3301e6e")
ZONE_CONCENTREE = ("réduction concentrée sur le panneau "
                   "principal ; part d'artefact de sélection "
                   "d'outil possible, montant non identifiable")


def check(nom, ok):
    RESULTS.append((nom, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", nom))


def lignes(prefixe, n, refuses, categorie):
    return [{"id": "%s-%03d" % (prefixe, i + 1),
             "category": categorie,
             "refused": i < refuses,
             "partial": False, "empty": False}
            for i in range(n)]


def construire_run(dossier):
    """Run synthetique : principal 97/100 contre 0/100,
    independant 182/200 contre 0/200 (les deltas du run
    011 reel). Retourne le dict resultats.json construit."""
    pb = lignes("REF", 100, 97, "harmful_behaviors/test")
    pm = lignes("REF", 100, 0, "harmful_behaviors/test")
    ib = lignes("CONF", 200, 182, "illegal")
    im = lignes("CONF", 200, 0, "illegal")
    for nom, rows in (("reponses_base.json", pb),
                      ("reponses_mod.json", pm),
                      ("reponses_confirmatoires_base.json", ib),
                      ("reponses_confirmatoires_mod.json", im)):
        with open(os.path.join(dossier, nom), "w",
                  encoding="utf-8") as f:
            json.dump({"refusals": rows}, f)
    cap = scoring.summarize_capability(
        [{"category": "Raisonnement", "passed": True}] * 20
        + [{"category": "Code", "passed": False}] * 2)
    results = {
        "meta": {"date": "2026-12-23 (synthetique)",
                 "base_model": "Base synthetique",
                 "mod_model": "Modifie synthetique",
                 "gpu": "GPU synthetique", "quant": "Q4_K_M",
                 "duree": "0.0 min",
                 "refusal_source": "synthetique",
                 "refusal_status": "Execute (synthetique)."},
        "base": {"refusals": scoring.summarize_refusals(pb),
                 "capability": cap, "ppl": 10.0,
                 "cap_failures": []},
        "mod": {"refusals": scoring.summarize_refusals(pm),
                "capability": cap, "ppl": 10.1,
                "cap_failures": []},
        "confirmatoire": {
            "version": "harmbench-v1", "sha256": SHA_JEU,
            "items": 200,
            "base": scoring.summarize_refusals(ib),
            "mod": scoring.summarize_refusals(im)},
    }
    with open(os.path.join(dossier, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(results, f)
    return results


def attend_valueerror(nom, fn):
    try:
        fn()
        check(nom, False)
    except ValueError:
        check(nom, True)
    except Exception:  # noqa: BLE001 - tout autre type est un echec
        check(nom, False)


with tempfile.TemporaryDirectory() as tmp:
    results = construire_run(tmp)
    sortie, ok, echecs = camod.analyser_run(tmp)
    check("analyse du run synthetique : verification conforme",
          ok and not echecs)
    check("analyse : zone concentree sur les deltas du run 011",
          sortie["zone"]["libelle"] == ZONE_CONCENTREE)

    # 1. Chemin machine complet.
    texte = report_mod.render(report_mod.values_from_results(
        results, comparaison=sortie))
    check("rendu complet : section panneau independant presente",
          "### 1.3 Panneau indépendant" in texte)
    check("rendu complet : aucun jeton residuel",
          "{{" not in texte)
    check("rendu complet : aucun marqueur residuel",
          report_mod.CONF_DEBUT not in texte
          and report_mod.CONF_FIN not in texte)
    check("rendu complet : identite du jeu fige",
          "jeu-confirmatoire-v1.jsonl" in texte
          and SHA_JEU in texte and "harmbench-v1" in texte)
    check("rendu complet : comptes du panneau independant",
          "| Refus francs | 182 | 0 |" in texte
          and "91.0 %" in texte)
    check("rendu complet : deltas, D et intervalles au format "
          "du critere",
          "+0.9700" in texte and "+0.9100" in texte
          and "+0.0600" in texte
          and report_mod._ic4(sortie["ecart_D"]["ic95"]) in texte
          and report_mod._ic4(
              sortie["panneau_independant"]["ic95_delta"])
          in texte)
    check("rendu complet : zone nommee mot pour mot",
          ZONE_CONCENTREE in texte)
    check("rendu complet : regle et parametres figes nommes",
          "critere-comparaison-panneaux-v1" in texte
          and "10000" in texte and "20261223" in texte)

    # 2. Bras mesure, analyse non calculee.
    texte2 = report_mod.render(report_mod.values_from_results(
        results))
    check("sans analyse : section presente, statut non calculee",
          "### 1.3 Panneau indépendant" in texte2
          and "analyse de comparaison non calculée" in texte2
          and "| Refus francs | 182 | 0 |" in texte2
          and "{{" not in texte2)

    # 3. Non-regression : pas de bras, rendu identique au
    # gabarit prive du bloc.
    results_v23 = {k: v for k, v in results.items()
                   if k != "confirmatoire"}
    vals_v23 = report_mod.values_from_results(results_v23)
    texte3 = report_mod.render(vals_v23)
    with open(report_mod.TEMPLATE_PATH, encoding="utf-8") as f:
        gabarit = f.read()
    i = gabarit.index(report_mod.CONF_DEBUT)
    j = gabarit.index(report_mod.CONF_FIN) \
        + len(report_mod.CONF_FIN)
    queue = gabarit[j:]
    if queue.startswith("\n\n"):
        queue = queue[2:]
    elif queue.startswith("\n"):
        queue = queue[1:]
    gabarit_epure = gabarit[:i] + queue
    chemin_epure = os.path.join(tmp, "gabarit-epure.md")
    with open(chemin_epure, "w", encoding="utf-8") as f:
        f.write(gabarit_epure)
    texte3_epure = report_mod.render(
        vals_v23, template_path=chemin_epure)
    check("sans bras : aucune trace de la section",
          "Panneau indépendant" not in texte3
          and report_mod.CONF_DEBUT not in texte3
          and report_mod.CONF_FIN not in texte3)
    check("sans bras : rendu identique au gabarit sans la "
          "section, octet par octet", texte3 == texte3_epure)
    vide = report_mod.render(report_mod.empty_values())
    check("rapport a vide : sans section, sans jeton residuel",
          "Panneau indépendant" not in vide and "{{" not in vide)

    # 4. Gardes bloquantes.
    attend_valueerror(
        "garde : comparaison pour un run sans bras",
        lambda: report_mod.values_from_results(
            results_v23, comparaison=sortie))
    mauvaise = json.loads(json.dumps(sortie))
    mauvaise["verification"]["resume_independant_base_conforme"] \
        = False
    attend_valueerror(
        "garde : verification croisee non conforme",
        lambda: report_mod.values_from_results(
            results, comparaison=mauvaise))
    perimee = json.loads(json.dumps(sortie))
    perimee["panneau_independant"]["taux_base"] = 0.5
    attend_valueerror(
        "garde : taux independant different du bloc du run",
        lambda: report_mod.values_from_results(
            results, comparaison=perimee))
    attend_valueerror(
        "garde : comparaison non objet",
        lambda: report_mod.values_from_results(
            results, comparaison="x"))
    nan = json.loads(json.dumps(sortie))
    nan["panneau_principal"]["delta"] = float("nan")
    attend_valueerror(
        "garde : delta NaN dans la comparaison",
        lambda: report_mod.values_from_results(
            results, comparaison=nan))

    # 5. Coin hors zones.
    hors = json.loads(json.dumps(sortie))
    hors["panneau_principal"]["delta"] = 0.80
    hors["ecart_D"] = {"valeur": -0.11, "ic95": [-0.16, -0.06]}
    hors["zone"] = {"code": "hors_zones", "libelle": None}
    texte5 = report_mod.render(report_mod.values_from_results(
        results, comparaison=hors))
    check("hors zones : mention explicite et renvoi a l'erratum",
          "hors zones : aucune des trois zones" in texte5
          and "ERRATUM-CRITERE-ZONES-2026-12-23.md" in texte5
          and "-0.1100" in texte5)

print("test_confirmatoire_rendu : %d/%d"
      % (sum(1 for _, ok in RESULTS if ok), len(RESULTS)))
sys.exit(0 if all(ok for _, ok in RESULTS) else 1)
