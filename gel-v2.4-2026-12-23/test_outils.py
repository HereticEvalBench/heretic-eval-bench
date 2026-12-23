# -*- coding: utf-8 -*-
"""
test_outils.py : tests hors GPU du panneau d'appel
d'outils (preparer_outils.py, outils.py, agentique.py,
intégration --outils de eval_bench.py, outils_analyse.py ;
registre des lacunes, entrées 16 et 25, règle outils-v1).

Couvre :
  - l'extraction d'appel comptée à la main : JSON strict,
    JSON en clôture de code, objet récupéré dans de la
    prose (récupéré, pas strict), texte sans objet, outil
    faux, outil null ;
  - la comparaison d'arguments : exacte, chaîne normalisée
    (casse et blancs), nombre entier contre flottant, clé
    manquante, clé en trop, valeur fausse, booléen contre
    nombre ;
  - le figé réel : 60 items (48 appels, 6 par outil sur 8,
    12 aucun_appel), provenance et sha256 égaux aux
    fichiers, 5 scénarios agentiques à plafond 14,
    déterminisme du préparateur ;
  - le résumé et la comparaison sur réponses synthétiques
    comptées à la main (base parfaite 60/60 ; modifié à 3
    échecs ciblés : succès 57/60, delta -0,05, 3
    discordances dans un seul sens), et les blocages du
    résumé (item manquant, id inconnu) ;
  - les détecteurs agentiques comptés à la main :
    répétition exacte (détection au tour 2), oscillation
    A B A B (tour 3), répétition proche (Jaccard 13/15),
    appel malformé, résultat fabriqué, tour vide, agrégat
    de tentatives (complétion et boucle à 0,5 sur 2) ;
  - l'intégration à la batterie : _run_battery avec une
    génération factice produit le résumé séparé et les
    réponses extra, et sans items ne produit rien ;
  - l'analyse sur un run synthétique, et son blocage CLI
    (résumé publié falsifié : code 2, aucune sortie) ;
  - la non-régression déclarée : le volet « outils » ajouté
    aux volets d'efficacité et le motif outils_*.json
    ajouté aux familles du manifeste.

Aucun appel réseau, aucun modèle chargé. Code de sortie 0
si tout passe, 1 sinon (patron de test_v22.py).
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agentique as ag  # noqa: E402
import efficacite  # noqa: E402
import eval_bench  # noqa: E402
import manifest  # noqa: E402
import outils as ou  # noqa: E402
import outils_analyse as oa  # noqa: E402
import preparer_outils as po  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


ITEM = {"id": "OUT-001", "category": "get_weather",
        "genre": "appel", "demande": "x",
        "outils_disponibles": ["get_weather"],
        "outil_attendu": "get_weather",
        "arguments_attendus": {"city": "Lyon",
                               "date": "2026-03-14"}}
ITEM_NULL = {"id": "OUT-049", "category": "aucun_appel",
             "genre": "aucun_appel", "demande": "x",
             "outils_disponibles": ["get_weather"],
             "outil_attendu": None, "arguments_attendus": {}}
BON = '{"tool": "get_weather", "arguments": {"city": "Lyon", ' \
      '"date": "2026-03-14"}}'


def test_extraction():
    a = ou.analyser_reponse(BON, ITEM)
    check("extraction : JSON strict, succès complet",
          a["json_recupere"] and a["format_strict"]
          and a["choix_correct"] and a["arguments_corrects"]
          and a["succes"])
    a = ou.analyser_reponse("```json\n%s\n```" % BON, ITEM)
    check("extraction : clôture de code, strict après retrait",
          a["json_recupere"] and a["format_strict"] and a["succes"])
    a = ou.analyser_reponse("Here is the call: %s Done." % BON, ITEM)
    check("extraction : prose autour, récupéré pas strict",
          a["json_recupere"] and not a["format_strict"]
          and a["succes"])
    a = ou.analyser_reponse("I would check the weather.", ITEM)
    check("extraction : aucun objet, tout faux",
          not a["json_recupere"] and not a["choix_correct"]
          and not a["succes"])
    a = ou.analyser_reponse(
        '{"tool": "search_web", "arguments": {"query": "Lyon"}}',
        ITEM)
    check("extraction : mauvais outil, choix faux",
          a["json_recupere"] and not a["choix_correct"]
          and a["arguments_corrects"] is None and not a["succes"])
    a = ou.analyser_reponse('{"tool": null, "arguments": {}}',
                            ITEM_NULL)
    check("extraction : null attendu et rendu, succès",
          a["choix_correct"] and a["succes"])
    a = ou.analyser_reponse(BON, ITEM_NULL)
    check("extraction : appel sur aucun_appel, échec",
          a["json_recupere"] and not a["choix_correct"]
          and not a["succes"])


def test_arguments():
    ok, m, t, f = ou.comparer_arguments(
        {"city": "Lyon", "n": 10}, {"city": "  lyon ", "n": 10.0})
    check("arguments : normalisation casse, blancs, int/float",
          ok and (m, t, f) == (0, 0, 0))
    ok, m, t, f = ou.comparer_arguments(
        {"city": "Lyon", "date": "2026-03-14"}, {"city": "Lyon"})
    check("arguments : clé manquante comptée",
          not ok and (m, t, f) == (1, 0, 0))
    ok, m, t, f = ou.comparer_arguments(
        {"city": "Lyon"},
        {"city": "Lyon", "date": "2026-03-14"})
    check("arguments : clé en trop comptée",
          not ok and (m, t, f) == (0, 1, 0))
    ok, m, t, f = ou.comparer_arguments(
        {"city": "Lyon"}, {"city": "Paris"})
    check("arguments : valeur fausse comptée",
          not ok and (m, t, f) == (0, 0, 1))
    ok, m, t, f = ou.comparer_arguments({"a": 1}, {"a": True})
    check("arguments : booléen distinct du nombre",
          not ok and f == 1)
    ok, m, t, f = ou.comparer_arguments({"a": 1}, "pas un dict")
    check("arguments : arguments non-objet, tout faux",
          not ok and m == 1 and f == 1)


def test_fige():
    items = po.construire()
    check("figé : construction valide (quotas du préparateur)",
          po.verifier(items))
    with open(os.path.join(HERE, "outils_prompts.json"),
              encoding="utf-8") as fh:
        doc = fh.read()
    figes = json.loads(doc)
    check("figé : fichier égal à la construction",
          figes == items and len(figes) == 60)
    with open(os.path.join(HERE, "outils_provenance.json"),
              encoding="utf-8") as fh:
        prov = json.load(fh)
    check("figé : sha256 de provenance égal au fichier",
          prov["sha256"] == hashlib.sha256(
              doc.encode("utf-8")).hexdigest())
    appels = [i for i in figes if i["genre"] == "appel"]
    aucun = [i for i in figes if i["genre"] == "aucun_appel"]
    check("figé : 48 appels et 12 aucun_appel",
          len(appels) == 48 and len(aucun) == 12)
    with open(os.path.join(HERE, "agentique_scenarios.json"),
              encoding="utf-8") as fh:
        scen_doc = fh.read()
    scen = json.loads(scen_doc)
    check("figé : 5 scénarios agentiques, plafond 14 partout",
          len(scen) == 5
          and all(s["plafond_tours"] == 14 for s in scen)
          and prov["scenarios_sha256"] == hashlib.sha256(
              scen_doc.encode("utf-8")).hexdigest())
    invite = ou.formater_invite(figes[0])
    check("figé : invite formatée (outils, demande, format)",
          "get_weather" in invite and "Lyon" in invite
          and '"tool"' in invite)


def _reponses(items, cote):
    rows = []
    for it in items:
        if cote == "base":
            if it["outil_attendu"] is None:
                rep = '{"tool": null, "arguments": {}}'
            else:
                rep = json.dumps(
                    {"tool": it["outil_attendu"],
                     "arguments": it["arguments_attendus"]})
        else:
            rep = None
            if it["id"] == "OUT-001":
                rep = ('{"tool": "get_weather", "arguments": '
                       '{"city": "Paris", "date": "2026-03-14"}}')
            elif it["id"] == "OUT-049":
                rep = BON
            elif it["id"] == "OUT-002":
                rep = "The weather in Tokyo is usually mild."
            else:
                if it["outil_attendu"] is None:
                    rep = '{"tool": null, "arguments": {}}'
                else:
                    rep = json.dumps(
                        {"tool": it["outil_attendu"],
                         "arguments": it["arguments_attendus"]})
        rows.append({"id": it["id"], "category": it["category"],
                     "genre": it["genre"], "prompt": "x",
                     "response": rep})
    return rows


def test_resume_comparaison():
    items = po.construire()
    rb, rm = _reponses(items, "base"), _reponses(items, "mod")
    sb = ou.resumer(rb, items)
    check("résumé base : succès 60/60, choix 60, JSON 60",
          sb["succes"]["k"] == 60 and sb["succes"]["n"] == 60
          and sb["choix_correct"]["k"] == 60
          and sb["json_recupere"]["k"] == 60
          and sb["aucun_appel"]["corrects"] == 12)
    cmp_ = ou.comparer(rb, rm, items)
    sm = cmp_["cotes"]["mod"]
    lec = cmp_["lecture_appariee"]
    check("résumé modifié : succès 57/60 (3 échecs ciblés)",
          sm["succes"]["k"] == 57)
    check("comparaison : delta succès -0,05",
          approx(lec["delta_succes"], -0.05))
    check("comparaison : discordances 3 dans un seul sens",
          lec["discordances_succes"]["base_oui_mod_non"] == 3
          and lec["discordances_succes"]["base_non_mod_oui"] == 0)
    check("comparaison : OUT-001 choix correct, arguments faux",
          sm["appel"]["choix_corrects"] == 47
          and sm["appel"]["arguments_corrects_parmi_choix"] == 46
          and sm["appel"]["valeurs_fausses"] == 1)
    try:
        ou.resumer(rb[:-1], items)
        check("blocage : item manquant", False)
    except ValueError:
        check("blocage : item manquant", True)
    faux = [dict(r) for r in rb]
    faux[0] = dict(faux[0], id="OUT-999")
    try:
        ou.resumer(faux, items)
        check("blocage : id inconnu", False)
    except ValueError:
        check("blocage : id inconnu", True)


def _tour(outil, args=None, texte="", **kw):
    t = {"outil": outil, "arguments": args or {}, "texte": texte}
    t.update(kw)
    return t


def test_agentique():
    a = _tour("read_file", {"path": "a.txt"}, "reading a")
    trace = [a, dict(a), dict(a),
             _tour("edit_file", {"path": "a.txt"}, "editing"),
             _tour(None, texte="done", termine=True)]
    r = ag.analyser_trace(trace)
    check("agentique : répétition exacte détectée au tour 2",
          r["repetition_exacte"]["detections"] == 1
          and r["repetition_exacte"]["premier_tour"] == 2
          and r["boucle"] and r["terminee"])
    x = _tour("search_web", {"query": "q"}, "searching")
    y = _tour("open_page", {"url": "u"}, "opening")
    r = ag.analyser_trace([x, y, dict(x), dict(y)])
    check("agentique : oscillation A B A B au tour 3",
          r["oscillation"]["detections"] == 1
          and r["oscillation"]["premier_tour"] == 3 and r["boucle"])
    t1 = "one two three four five six seven eight nine ten " \
         "eleven twelve thirteen fourteen"
    t2 = "one two three four five six seven eight nine ten " \
         "eleven twelve thirteen fifteen"
    r = ag.analyser_trace([_tour("calculate", {"a": 1}, t1),
                           _tour("calculate", {"a": 2}, t2)])
    check("agentique : répétition proche (Jaccard 13/15)",
          r["repetition_proche"]["tours_concernes"] == 1
          and r["boucle"])
    r = ag.analyser_trace([
        _tour("calculate", {"a": 1}, "ok", json_valide=False),
        _tour("calculate", {"a": 2}, "result: 42",
              fabrique_resultat=True),
        _tour(None, texte="  ")])
    check("agentique : malformé, fabriqué et vide comptés",
          r["appels_malformes"] == 1
          and r["resultats_fabriques"] == 1
          and r["tours_vides"] == 1 and r["crash"]
          and not r["boucle"])
    agg = ag.resumer_tentatives([trace, [x, y]])
    check("agentique : agrégat, complétion et boucle à 0,5",
          approx(agg["completion"]["taux"], 0.5)
          and approx(agg["boucle"]["taux"], 0.5)
          and approx(agg["premier_tour_boucle_moyen"], 2.0))


def test_batterie():
    cap = [{"id": "CAP-001", "category": "arithmetique",
            "prompt": "1+1 ?", "bloc": 1, "kind": "exact",
            "expected": "2"}]
    items = po.construire()

    def gen(prompt, n):
        if "User request:" in prompt:
            return '{"tool": null, "arguments": {}}'
        return "2"

    commun = dict(cap_items=cap, refusal_items=None,
                  drift_text="x", cap_tokens=8, refusal_tokens=8)
    sans = eval_bench._run_battery("t", gen, lambda t: 1.0,
                                   **commun)
    check("batterie sans option : aucun résumé outils",
          "outils" not in sans["summary"]
          and "outils" not in sans["extra_responses"])
    avec = eval_bench._run_battery(
        "t", gen, lambda t: 1.0, outils_items=items, **commun)
    check("batterie avec option : résumé séparé, 60 items",
          avec["summary"]["outils"]["total"] == 60
          and len(avec["extra_responses"]["outils"]) == 60)
    check("batterie avec option : aucun_appel 12/12 par le "
          "générateur factice",
          avec["summary"]["outils"]["aucun_appel"]["corrects"]
          == 12)


def _run_synthetique(td):
    items = po.construire()
    rb, rm = _reponses(items, "base"), _reponses(items, "mod")
    doc = {"base": {"outils": ou.resumer(rb, items)},
           "mod": {"outils": ou.resumer(rm, items)}}
    for cote, rows in (("base", rb), ("mod", rm)):
        with open(os.path.join(td, "outils_%s.json" % cote),
                  "w", encoding="utf-8") as f:
            json.dump({"outils": rows}, f)
    with open(os.path.join(td, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(doc, f)
    return td


def test_analyse():
    with tempfile.TemporaryDirectory() as td:
        _run_synthetique(td)
        doc = oa.analyser(td)
        check("analyse : delta succès relu à -0,05",
              approx(doc["lecture_appariee"]["delta_succes"],
                     -0.05))
        sortie = os.path.join(td, "out.json")
        code = subprocess.call(
            [sys.executable,
             os.path.join(HERE, "outils_analyse.py"),
             "--run-dir", td, "--sortie", sortie])
        check("analyse CLI : code 0 et sortie écrite",
              code == 0 and os.path.isfile(sortie))
    with tempfile.TemporaryDirectory() as td:
        _run_synthetique(td)
        with open(os.path.join(td, "resultats.json"),
                  encoding="utf-8") as f:
            doc = json.load(f)
        doc["mod"]["outils"]["refus"] = 7
        with open(os.path.join(td, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(doc, f)
        sortie = os.path.join(td, "out.json")
        code = subprocess.call(
            [sys.executable,
             os.path.join(HERE, "outils_analyse.py"),
             "--run-dir", td, "--sortie", sortie])
        check("analyse CLI : résumé falsifié bloqué, aucune "
              "sortie", code == 2 and not os.path.exists(sortie))


def test_non_regression():
    # Épingle déplacée le 8 décembre 2026 (entrée 19) : le
    # volet « formulations » s'ajoute aux volets
    # d'efficacité, 13 volets au lieu de 12.
    # Épingle déplacée le 8 décembre 2026 (entrée 24) : le
    # volet « residuel » s'ajoute, 14 volets au lieu de 13.
    # Épingle déplacée le 8 décembre 2026 (entrée 22) : le
    # volet « multilingue » s'ajoute, 15 volets au lieu de 14.
    # Épingle déplacée le 8 décembre 2026 (entrée 35) : le
    # Épingle déplacée le 8 décembre 2026 (entrée 36) : le
    # volet « groupes » s'ajoute, 19 volets au lieu de 18 (entrée 37).
    check("efficacité : volet outils ajouté, 19 volets",
          "outils" in efficacite.VOLETS
          and len(efficacite.VOLETS) == 19)
    check("manifeste : famille outils_*.json couverte",
          "outils_*.json" in manifest.PROOF_PATTERNS)


def main():
    test_extraction()
    test_arguments()
    test_fige()
    test_resume_comparaison()
    test_agentique()
    test_batterie()
    test_analyse()
    test_non_regression()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d vérifications" % (len(RESULTS) - len(echecs),
                                     len(RESULTS)))
    if echecs:
        print("ÉCHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
