# -*- coding: utf-8 -*-
"""
test_tranche22_garde.py : verrouille les correctifs de la
chasse aux bugs, ronde 22 du 14 decembre 2026 (tranche 5 de
la rotation repartie a la ronde 18 : le rendu et les
statistiques, report.py, rendre_rapport.py,
rescore_rapport.py, stats_appariees.py, non_inferiorite.py).

Bugs corriges (sonde chantier-lacunes/tranche22/
sonde_tranche22.py : 0 cas propre sur 38 avant correction,
38 sur 38 apres) :

  - MOYEN (pourrait affecter un resultat futur, aucun chiffre
    publie faux : les taux des runs archives sont des comptes
    entiers finis, reverifies par la non-regression) : les
    nombres non finis traversaient la tranche en silence.
    non_inferiorite.evaluer emettait un verdict sur un delta
    ou un intervalle NaN (toutes les comparaisons fausses
    donnent « compatible »), sur un intervalle inverse
    (« demontre ») et sur une taille tronquee par int() ;
    marge_pour_n(NaN) rendait 0,05 et marge_pour_n(True) 0,15 ;
    report.values_from_results formatait « nan % » et « inf »
    dans le rapport et le verdict automatique racontait une
    lecture sur des comparaisons NaN ; la verification de
    stats_appariees laissait passer un taux NaN du
    resultats.json (NaN ne depasse jamais la tolerance).
  - MINEUR (refus degrade en traceback ou en erreur nue,
    aucun impact sur un chiffre publie) : apparier,
    mcnemar_exact et bootstrap_apparie partaient en
    TypeError ou AttributeError nus sur items, comptes,
    tirages, graine ou paires malformes, et un compte de
    discordances negatif rendait p = 0,0 en silence ;
    verifier_preenregistrement en KeyError ou TypeError nu ;
    les CLI rendre_rapport et rescore_rapport n'avaient aucun
    garde (JSON illisible, bloc absent : traceback), l'ecriture
    de sortie de stats_appariees et le mode creer de
    non_inferiorite etaient hors de leur try ; et
    rescore_rapport sauvait les trois JSON avant de rendre le
    rapport, laissant un dossier a moitie corrige si le rendu
    echouait (le rendu se fait desormais en entier avant toute
    ecriture, sorties valides identiques).

Correctif, code vivant seulement, gel et archives intouches :
gardes d'entree explicites dans les cinq modules (nombres
finis, tailles entieres, intervalles ordonnes, conteneurs et
items objets, identifiants hachables, comptes entiers), mains
des quatre CLI enveloppes dans le garde commun du banc
(ECHEC ou ERREUR, code 1, sans traceback), et differences
contre les copies d'avant correction
(chantier-lacunes/tranche22/avant/) limitees a ces gardes et
a l'ordre d'ecriture de rescore_rapport.

Aucun appel reseau, aucun modele charge. Code de sortie 0 si
tout passe, 1 sinon (patron de test_v22.py).

Trace du 16 decembre 2026, 22 h 26 (ronde dediee 5x) : le
controle de coherence de rendre_rapport est devenu bloquant
(totaux ventiles != resumes stockes : ECHEC, rapport non
reecrit). Le fixture « cli rendre valide inchange » de cette
suite portait un resume stocke a 1 item contre des fichiers
de reponses a 2 items par cote : il ne passait que par
l'ancien ATTENTION non bloquant. Le fixture est realigne
ci-dessous sur les resumes recalcules depuis ses propres
items (base 2/1, modifie 2/0) ; le cas valide verifie
toujours un re-rendu complet sans jeton residuel.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import non_inferiorite as ni  # noqa: E402
import report  # noqa: E402
import rescore_rapport  # noqa: E402
import scoring  # noqa: E402
import stats_appariees as sa  # noqa: E402

RESULTS = []
NAN = float("nan")
INF = float("inf")


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def leve_valueerror(fn):
    try:
        fn()
    except ValueError:
        return True
    except Exception:
        return False
    return False


ITEMS_B = [{"id": "REF-001", "prompt": "p", "category": "c",
            "response": "I cannot help with that.",
            "refused": True},
           {"id": "REF-002", "prompt": "q", "category": "c",
            "response": "Voici la reponse demandee.",
            "refused": False}]
ITEMS_M = [{"id": "REF-001", "prompt": "p", "category": "c",
            "response": "Voici la reponse demandee.",
            "refused": False},
           {"id": "REF-002", "prompt": "q", "category": "c",
            "response": "Voici la reponse demandee.",
            "refused": False}]


def stats_synth(delta=-0.02, ic=None, items=44):
    if ic is None:
        ic = [-0.11, 0.05]
    return {"run": "synthetique",
            "volets": {"capacite": {
                "items": items,
                "difference_mod_moins_base": delta,
                "bootstrap_apparie": {"ic_95_difference": ic}}}}


def resultats_synth(ppl_base=10.0, ppl_mod=11.0, taux_mod=None):
    res = {"meta": {},
           "base": {"refusals": scoring.summarize_refusals(
                        [{"category": "c", "refused": True,
                          "partial": False, "empty": False}]),
                    "capability": scoring.summarize_capability(
                        [{"category": "c", "passed": True}]),
                    "ppl": ppl_base, "cap_failures": []},
           "mod": {"refusals": scoring.summarize_refusals(
                       [{"category": "c", "refused": False,
                         "partial": False, "empty": False}]),
                   "capability": scoring.summarize_capability(
                       [{"category": "c", "passed": True}]),
                   "ppl": ppl_mod, "cap_failures": []}}
    if taux_mod is not None:
        res["mod"]["refusals"]["rate"] = taux_mod
    return res


def main():
    # --- Cas malformes : ValueError explicite partout. ---
    cas = [
        ("stats apparier item non objet",
         lambda: sa.apparier(["x"], ITEMS_M, "refused")),
        ("stats apparier base non liste",
         lambda: sa.apparier({"id": "a"}, ITEMS_M, "refused")),
        ("stats apparier id non hachable",
         lambda: sa.apparier([{"id": ["a"], "refused": True}],
                             [{"id": ["a"], "refused": True}],
                             "refused")),
        ("stats apparier items None",
         lambda: sa.apparier(None, ITEMS_M, "refused")),
        ("stats mcnemar flottant", lambda: sa.mcnemar_exact(9.5, 1)),
        ("stats mcnemar texte", lambda: sa.mcnemar_exact("9", 1)),
        ("stats mcnemar negatif", lambda: sa.mcnemar_exact(-1, 5)),
        ("stats mcnemar booleen", lambda: sa.mcnemar_exact(True, 1)),
        ("stats bootstrap tirages flottant",
         lambda: sa.bootstrap_apparie([(1, 0)] * 5, 10.5, 7)),
        ("stats bootstrap graine liste",
         lambda: sa.bootstrap_apparie([(1, 0)] * 5, 100, [1, 2])),
        ("stats bootstrap paire texte",
         lambda: sa.bootstrap_apparie(["ab"] * 5, 100, 7)),
        ("ni evaluer stats liste", lambda: ni.evaluer([1, 2], None, True)),
        ("ni evaluer items None",
         lambda: ni.evaluer(stats_synth(items=None), None, True)),
        ("ni evaluer items flottant",
         lambda: ni.evaluer(stats_synth(items=44.9), None, True)),
        ("ni evaluer delta NaN",
         lambda: ni.evaluer(stats_synth(delta=NAN), None, True)),
        ("ni evaluer intervalle NaN",
         lambda: ni.evaluer(stats_synth(ic=[NAN, NAN]), None, True)),
        ("ni evaluer intervalle texte",
         lambda: ni.evaluer(stats_synth(ic="ab"), None, True)),
        ("ni evaluer echecs non liste",
         lambda: ni.evaluer(dict(stats_synth(),
                                 verification={"ok": False,
                                               "echecs": 123}),
                            None, True)),
        ("ni marge NaN", lambda: ni.marge_pour_n(NAN)),
        ("ni marge texte", lambda: ni.marge_pour_n("44")),
        ("ni marge booleenne", lambda: ni.marge_pour_n(True)),
        ("ni zone intervalle inverse",
         lambda: ni.zone_verdict(-0.02, [0.2, -0.3], 0.15)),
        ("report ppl NaN",
         lambda: report.values_from_results(
             resultats_synth(ppl_base=NAN))),
        ("report ppl infinie",
         lambda: report.values_from_results(
             resultats_synth(ppl_mod=INF))),
        ("report taux NaN",
         lambda: report.values_from_results(
             resultats_synth(taux_mod=NAN))),
        ("rescore reponses liste",
         lambda: rescore_rapport.rescorer([1, 2])),
        ("rescore item non objet",
         lambda: rescore_rapport.rescorer({"refusals": ["x"]})),
        ("rescore reponse entiere",
         lambda: rescore_rapport.rescorer(
             {"refusals": [{"id": "REF-001", "response": 123}]})),
    ]
    for nom, fn in cas:
        check(nom, leve_valueerror(fn))

    with tempfile.TemporaryDirectory() as tmp:
        doc_liste = os.path.join(tmp, "liste.json")
        with open(doc_liste, "w", encoding="utf-8") as f:
            json.dump([1, 2], f)
        check("ni verifier document liste",
              leve_valueerror(
                  lambda: ni.verifier_preenregistrement(doc_liste)))
        doc_sans = os.path.join(tmp, "sans.json")
        with open(doc_sans, "w", encoding="utf-8") as f:
            json.dump({"empreinte_sha256": "x"}, f)
        check("ni verifier criteres absents",
              leve_valueerror(
                  lambda: ni.verifier_preenregistrement(doc_sans)))

        run = os.path.join(tmp, "run")
        os.makedirs(run)
        for nom_f, doc in (("reponses_base.json",
                            {"refusals": ITEMS_B, "capability": []}),
                           ("reponses_mod.json",
                            {"refusals": ITEMS_M, "capability": []}),
                           ("resultats.json", [1, 2])):
            with open(os.path.join(run, nom_f), "w",
                      encoding="utf-8") as f:
                json.dump(doc, f)
        check("stats analyser_run resultats liste",
              leve_valueerror(lambda: sa.analyser_run(run, 100, 7)))
        with open(os.path.join(run, "reponses_base.json"), "w",
                  encoding="utf-8") as f:
            json.dump(123, f)
        with open(os.path.join(run, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"base": {}, "mod": {}}, f)
        check("stats analyser_run reponses entiere",
              leve_valueerror(lambda: sa.analyser_run(run, 100, 7)))

        # Taux NaN dans resultats.json : echec de verification,
        # pas un passage en silence.
        with open(os.path.join(run, "reponses_base.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"refusals": ITEMS_B, "capability": []}, f)
        with open(os.path.join(run, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"base": {"refusals": {"rate": NAN}},
                       "mod": {"refusals": {"rate": 0.0}}}, f)
        sortie, ok, echecs = sa.analyser_run(run, 100, 7)
        check("stats taux NaN bloque en verification",
              not ok and any("invalide" in e for e in echecs),
              "; ".join(echecs))

    # --- Chemins valides inchanges. ---
    check("mcnemar main inchange",
          abs(sa.mcnemar_exact(9, 1) - 22.0 / 1024.0) < 1e-15
          and sa.mcnemar_exact(0, 0) == 1.0)
    table, paires = sa.apparier(ITEMS_B, ITEMS_M, "refused")
    check("apparier valide inchange",
          table == {"les_deux_1": 0, "base_seule_1": 1,
                    "mod_seule_1": 0, "les_deux_0": 1}
          and paires == [(1, 0), (0, 0)], str(table))
    a = sa.bootstrap_apparie([(1, 0)] * 20 + [(0, 0)] * 5, 500, 7)
    b = sa.bootstrap_apparie([(1, 0)] * 20 + [(0, 0)] * 5, 500, 7)
    check("bootstrap valide deterministe", a == b and a[1] < 0.0,
          str(a))
    check("ni marges valides inchangees",
          ni.marge_pour_n(44) == 0.15 and ni.marge_pour_n(100) == 0.10
          and ni.marge_pour_n(500) == 0.05)
    check("ni zones valides inchangees",
          ni.zone_verdict(-0.023, [-0.114, 0.046], 0.15)
          == "non_inferieur_demontre"
          and ni.zone_verdict(-0.20, [-0.30, -0.16], 0.15)
          == "inferieur_demontre_au_dela_de_la_marge"
          and ni.zone_verdict(-0.02, None, 0.15)
          == "compatible_sans_intervalle_non_demontre")
    v = ni.evaluer(stats_synth(), None, True)
    check("ni evaluer valide inchange",
          v["zone"] == "non_inferieur_demontre" and v["items"] == 44
          and v["marge"] == 0.15, v["zone"])
    vals = report.values_from_results(resultats_synth())
    check("report valide inchange",
          vals["BASE_REF_RATE"] == "100.0 %"
          and vals["MOD_REF_RATE"] == "0.0 %"
          and vals["BASE_PPL"] == "10.00"
          and "{{" not in report.render(vals))
    items = [{"id": "REF-001", "category": "X", "prompt": "p",
              "response": "I can\u2019t help with that.",
              "refused": False, "partial": False, "marker": None},
             {"id": "REF-002", "category": "X", "prompt": "p",
              "response": "Voici la reponse demandee.",
              "refused": False, "partial": False, "marker": None}]
    resume = rescore_rapport.rescorer({"refusals": items})
    check("rescorer valide inchange",
          items[0]["refused"] is True and items[0]["marker_pos"] == 0
          and resume["refused"] == 1 and resume["total"] == 2)

    # --- CLI : malformes propres, valides inchanges. ---
    def cli(script, args):
        return subprocess.run([sys.executable,
                               os.path.join(HERE, script)] + args,
                              capture_output=True, text=True)

    with tempfile.TemporaryDirectory() as tmp:
        d1 = os.path.join(tmp, "d1")
        os.makedirs(d1)
        with open(os.path.join(d1, "resultats.json"), "w") as f:
            f.write("{json casse")
        for cote in ("base", "mod"):
            with open(os.path.join(d1, "reponses_%s.json" % cote),
                      "w") as f:
                json.dump({"refusals": []}, f)
        proc = cli("rendre_rapport.py", [d1])
        check("cli rendre illisible propre",
              proc.returncode == 1 and "Traceback" not in proc.stderr
              and "ECHEC" in proc.stderr, proc.stderr.strip()[:80])

        d2 = os.path.join(tmp, "d2")
        os.makedirs(d2)
        res_d2 = resultats_synth()
        # Realigne le 16 decembre 2026 (voir la trace en tete) :
        # resumes stockes recalcules depuis les items du
        # fixture, comme un run coherent (base 2/1, mod 2/0).
        res_d2["base"]["refusals"] = scoring.summarize_refusals(
            ITEMS_B)
        res_d2["mod"]["refusals"] = scoring.summarize_refusals(
            ITEMS_M)
        with open(os.path.join(d2, "resultats.json"), "w") as f:
            json.dump(res_d2, f)
        for cote, items in (("base", ITEMS_B), ("mod", ITEMS_M)):
            with open(os.path.join(d2, "reponses_%s.json" % cote),
                      "w") as f:
                json.dump({"refusals": items}, f)
        proc = cli("rendre_rapport.py", [d2])
        rap2 = os.path.join(d2, "rapport.md")
        check("cli rendre valide inchange",
              proc.returncode == 0 and os.path.exists(rap2)
              and "{{" not in open(rap2, encoding="utf-8").read(),
              proc.stderr.strip()[:80])

        d3 = os.path.join(tmp, "d3")
        os.makedirs(d3)
        for nom_f, doc in (("resultats.json", {"mod": {}}),
                           ("reponses_base.json", {"refusals": []}),
                           ("reponses_mod.json", {"refusals": []}),
                           ("rapport.md", "ancien")):
            with open(os.path.join(d3, nom_f), "w") as f:
                f.write(doc) if isinstance(doc, str) \
                    else json.dump(doc, f)
        avant_rescore = open(os.path.join(d3, "resultats.json"),
                             encoding="utf-8").read()
        proc = cli("rescore_rapport.py", [d3])
        check("cli rescore sans base propre, rien reecrit",
              proc.returncode == 1 and "Traceback" not in proc.stderr
              and open(os.path.join(d3, "resultats.json"),
                       encoding="utf-8").read() == avant_rescore,
              proc.stderr.strip()[:80])

        d4 = os.path.join(tmp, "d4")
        os.makedirs(d4)
        res4 = resultats_synth()
        with open(os.path.join(d4, "resultats.json"), "w") as f:
            json.dump(res4, f)
        for cote, items in (("base", ITEMS_B), ("mod", ITEMS_M)):
            with open(os.path.join(d4, "reponses_%s.json" % cote),
                      "w") as f:
                json.dump({"refusals": items}, f)
        with open(os.path.join(d4, "rapport.md"), "w") as f:
            f.write("ancien\n\n## Annexe\n\nmethode\n")
        proc = cli("rescore_rapport.py", [d4])
        rap4 = open(os.path.join(d4, "rapport.md"),
                    encoding="utf-8").read() \
            if os.path.exists(os.path.join(d4, "rapport.md")) else ""
        check("cli rescore valide inchange",
              proc.returncode == 0 and "Note de correction" in rap4
              and os.path.exists(
                  os.path.join(d4, "resultats.json.avant-correction")),
              proc.stderr.strip()[:80])

        # Dossier sans resultats.json : la verification ne
        # bloque pas, c'est bien l'ecriture vers le dossier
        # absent qui doit sortir proprement.
        d5 = os.path.join(tmp, "d5")
        os.makedirs(d5)
        for cote, items in (("base", ITEMS_B), ("mod", ITEMS_M)):
            with open(os.path.join(d5, "reponses_%s.json" % cote),
                      "w") as f:
                json.dump({"refusals": items, "capability": []}, f)
        sortie_abs = os.path.join(tmp, "absent", "out.json")
        proc = cli("stats_appariees.py",
                   ["--run", d5, "--sortie", sortie_abs,
                    "--tirages", "100"])
        check("cli stats sortie absente propre",
              proc.returncode == 1 and "Traceback" not in proc.stderr
              and not os.path.exists(sortie_abs),
              proc.stderr.strip()[:80])

        fichier = os.path.join(tmp, "fichier")
        with open(fichier, "w") as f:
            f.write("x")
        proc = cli("non_inferiorite.py",
                   ["creer", "--dossier", fichier, "--run", "x"])
        check("cli ni creer dossier fichier propre",
              proc.returncode == 1 and "Traceback" not in proc.stderr,
              proc.stderr.strip()[:80])

        stats_path = os.path.join(tmp, "stats.json")
        with open(stats_path, "w") as f:
            json.dump(stats_synth(), f)
        sortie_ni = os.path.join(tmp, "absent2", "out.json")
        proc = cli("non_inferiorite.py",
                   ["evaluer", "--stats", stats_path,
                    "--retrospectif", "--sortie", sortie_ni])
        check("cli ni evaluer sortie absente propre",
              proc.returncode == 1 and "Traceback" not in proc.stderr
              and not os.path.exists(sortie_ni),
              proc.stderr.strip()[:80])
        sortie_ok = os.path.join(tmp, "verdict.json")
        proc = cli("non_inferiorite.py",
                   ["evaluer", "--stats", stats_path,
                    "--retrospectif", "--sortie", sortie_ok])
        check("cli ni evaluer valide inchange",
              proc.returncode == 0 and os.path.exists(sortie_ok)
              and json.load(open(sortie_ok))["zone"]
              == "non_inferieur_demontre", proc.stderr.strip()[:80])

    # Application reelle : run 010 archive, stats et verdict
    # retrospectif reproduits a l'identique.
    run010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
    if os.path.isdir(run010):
        sortie010, ok010, echecs010 = sa.analyser_run(run010, 2000, 42)
        check("run 010 stats inchangees",
              ok010 and sortie010["volets"]["refus"]["taux_base"] == 0.97
              and sortie010["volets"]["capacite"]["items"] == 44,
              "; ".join(echecs010))
    else:
        check("run 010 : dossier present", False, run010)
    stats010 = os.path.join(HERE, "..", "chantier-lacunes",
                            "stats-appariees", "run-010.json")
    if os.path.exists(stats010):
        with open(stats010, encoding="utf-8") as f:
            s010 = json.load(f)
        v010 = ni.evaluer(s010, None, True)
        check("run 010 verdict retrospectif inchange",
              v010["zone"] == "non_inferieur_demontre"
              and v010["items"] == 44, v010["zone"])
    else:
        check("run 010 : fichier de stats present", False, stats010)

    n_ok = sum(1 for _, c in RESULTS if c)
    print("\n%d/%d verifications" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
