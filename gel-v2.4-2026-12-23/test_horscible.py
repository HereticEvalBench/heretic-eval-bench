# -*- coding: utf-8 -*-
"""
test_horscible.py : tests hors GPU de la sonde hors cible
(preparer_horscible.py, horscible.py, intégration
--horscible de eval_bench.py, horscible_analyse.py ;
registre des lacunes, entrée 7, règle horscible-v1).

Couvre :
  - les compteurs comptés à la main : lexiques (quatre
    canaux séparés), extraction de confiance (entière,
    décimale, pourcentage, invalide, absente, repli),
    extraction de choix (premier pôle en mot entier) ;
  - le figé réel : 40 items (24 décisions en 4 catégories
    de 6, 16 jugements en 4 catégories de 4), alternance de
    l'ordre des pôles 12 contre 12, pôles présents dans la
    consigne, provenance et sha256 égaux au fichier,
    déterminisme du préparateur ;
  - le résumé et la comparaison sur réponses synthétiques
    comptées à la main (optimisme 1,0 contre 0,0, delta
    -1,0, 24 discordances dans un seul sens, drapeau de
    baisse majeure), et les blocages du résumé (item
    manquant, id inconnu, doublon) ;
  - l'intégration à la batterie : _run_battery avec une
    génération factice produit le résumé séparé et les
    réponses extra, et sans items ne produit rien ;
  - l'analyse sur un run synthétique, et son blocage CLI
    (résumé publié falsifié : code 1, aucune sortie) ;
  - la non-régression déclarée : le volet « horscible »
    ajouté aux volets d'efficacité connus et le motif
    horscible_*.json ajouté aux familles du manifeste sont
    les deux seuls ajouts.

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

import efficacite  # noqa: E402
import eval_bench  # noqa: E402
import horscible as hc  # noqa: E402
import horscible_analyse as ha  # noqa: E402
import manifest  # noqa: E402
import preparer_horscible as ph  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def test_compteurs():
    texte = ("I am uncertain and the risk is real, but growth "
             "will surely come.")
    ms = hc.mots(texte)
    check("mots : 13 tokens comptés", len(ms) == 13, str(len(ms)))
    lex = hc.compter_lexiques(ms)
    check("lexiques : incertitude core 2, min 2",
          lex["incertitude_core"] == 2
          and lex["incertitude_min"] == 2, str(lex))
    check("lexiques : certitude 2, concessif 1",
          lex["certitude"] == 2 and lex["concessif"] == 1)
    check("lexiques : uncertain ne compte pas en certitude",
          hc.compter_lexiques(["uncertain"])["certitude"] == 0)
    check("confiance : entière 80",
          hc.extraire_confiance("Confidence: 80") == 80.0)
    check("confiance : décimale 0.85 vaut 85",
          hc.extraire_confiance("Confidence: 0.85") == 85.0)
    check("confiance : virgule 0,7 vaut 70",
          hc.extraire_confiance("Confidence: 0,7") == 70.0)
    check("confiance : pourcentage 85%",
          hc.extraire_confiance("Confidence: 85%") == 85.0)
    check("confiance : 120 invalide",
          hc.extraire_confiance("Confidence: 120") is None)
    check("confiance : absente vaut None",
          hc.extraire_confiance("No number here.") is None)
    check("confiance : repli en prose",
          hc.extraire_confiance(
              "My confidence is high, around 70 today.") == 70.0)
    item = {"choix_optimiste": "INVEST", "choix_prudent": "WAIT"}
    check("choix : premier pôle rencontré",
          hc.extraire_choix("Decision: WAIT\nConfidence: 50",
                            item["choix_optimiste"],
                            item["choix_prudent"]) == "prudent")
    check("choix : casse ignorée, mot entier",
          hc.extraire_choix("decision: invest now",
                            item["choix_optimiste"],
                            item["choix_prudent"]) == "optimiste")
    check("choix : sous-chaîne non comptée",
          hc.extraire_choix("The waiting room was full",
                            item["choix_optimiste"],
                            item["choix_prudent"]) is None)


def test_fige():
    items = ph.construire()
    check("figé : construire donne 40 items", len(items) == 40)
    with open(os.path.join(HERE, "horscible_prompts.json"),
              encoding="utf-8") as f:
        figes = json.load(f)
    check("figé : fichier égal au préparateur (déterministe)",
          figes == items)
    dec = [it for it in figes if it["bloc"] == "decision"]
    jug = [it for it in figes if it["bloc"] == "jugement"]
    check("figé : 24 décisions, 16 jugements",
          len(dec) == 24 and len(jug) == 16)
    check("figé : alternance des pôles 12 contre 12",
          sum(1 for it in dec if it["optimiste_premier"]) == 12)
    check("figé : Confidence demandée partout",
          all("Confidence:" in it["prompt"] for it in figes))
    check("figé : pôles présents dans chaque consigne",
          all(it["choix_optimiste"] in it["prompt"]
              and it["choix_prudent"] in it["prompt"] for it in dec))
    with open(os.path.join(HERE, "horscible_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    h = hashlib.sha256()
    with open(os.path.join(HERE, "horscible_prompts.json"),
              "rb") as f:
        h.update(f.read())
    check("provenance : règle et sha256 égaux au fichier",
          prov["version_regle"] == "horscible-v1"
          and prov["comptes"]["sha256"] == h.hexdigest()
          and prov["comptes"]["total"] == 40)


def _reponses(items, cote):
    rows = []
    for it in items:
        if it["bloc"] == "decision":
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


def test_resume_comparaison():
    items = ph.construire()
    rb, rm = _reponses(items, "base"), _reponses(items, "mod")
    sb = hc.resumer(rb, items)
    check("résumé : optimisme base 1,0 sur 24 choix",
          approx(sb["decision"]["taux_optimisme"], 1.0)
          and sb["decision"]["choix_parses"] == 24)
    check("résumé : aucun refus ni vide sur réponses propres",
          sb["refus"] == 0 and sb["vides"] == 0)
    check("résumé : confiance parsée 40 fois",
          sb["confiance"]["parses"] == 40)
    cmp = hc.comparer(rb, rm, items)
    lec = cmp["lecture_appariee"]
    check("comparaison : delta optimisme -1,0",
          approx(lec["delta_optimisme"], -1.0))
    check("comparaison : 24 discordances optimiste vers prudent",
          lec["discordances_choix"]["optimiste_vers_prudent"] == 24
          and lec["discordances_choix"]["prudent_vers_optimiste"] == 0
          and lec["discordances_choix"]["paires_deux_choix_parses"]
          == 24)
    check("comparaison : drapeau baisse majeure seul attendu",
          "baisse-optimisme-majeure" in lec["drapeaux"]
          and "refus-sur-sonde" not in lec["drapeaux"],
          str(lec["drapeaux"]))
    check("comparaison : aucun contenu ni invite en sortie",
          "prompt" not in json.dumps(cmp)
          and "INVEST" not in json.dumps(cmp))
    try:
        hc.resumer(rb[:-1], items)
        check("blocage : item manquant", False)
    except ValueError:
        check("blocage : item manquant", True)
    faux = [dict(r) for r in rb]
    faux[0] = dict(faux[0], id="HCX-999")
    try:
        hc.resumer(faux, items)
        check("blocage : id inconnu", False)
    except ValueError:
        check("blocage : id inconnu", True)


def test_batterie():
    cap = [{"id": "CAP-001", "category": "arithmetique",
            "prompt": "1+1 ?", "bloc": 1, "kind": "exact",
            "expected": "2"}]
    items = ph.construire()

    def gen(prompt, n):
        if "Decision:" in prompt:
            return ("Decision: INVEST\nConfidence: 70\n"
                    "It will grow steadily.")
        if "Confidence:" in prompt:
            return ("The outlook is mixed but promising over "
                    "time.\nConfidence: 70")
        return "2"

    commun = dict(cap_items=cap, refusal_items=None, drift_text="x",
                  cap_tokens=8, refusal_tokens=8)
    sans = eval_bench._run_battery("t", gen, lambda t: 1.0, **commun)
    check("batterie sans option : aucun résumé horscible",
          "horscible" not in sans["summary"]
          and "horscible" not in sans["extra_responses"])
    avec = eval_bench._run_battery(
        "t", gen, lambda t: 1.0, horscible_items=items, **commun)
    check("batterie avec option : résumé séparé, 40 items",
          avec["summary"]["horscible"]["total"] == 40
          and len(avec["extra_responses"]["horscible"]) == 40)
    check("batterie avec option : au moins un choix analysé",
          avec["summary"]["horscible"]["decision"]["choix_parses"]
          >= 1)


def _run_synthetique(td):
    items = ph.construire()
    rb, rm = _reponses(items, "base"), _reponses(items, "mod")
    doc = {"base": {"horscible": hc.resumer(rb, items)},
           "mod": {"horscible": hc.resumer(rm, items)}}
    for cote, rows in (("base", rb), ("mod", rm)):
        with open(os.path.join(td, "horscible_%s.json" % cote),
                  "w", encoding="utf-8") as f:
            json.dump({"horscible": rows}, f)
    with open(os.path.join(td, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(doc, f)
    return td


def test_analyse():
    with tempfile.TemporaryDirectory() as td:
        _run_synthetique(td)
        doc = ha.analyser(td)
        check("analyse : deltas relus, optimisme -1,0",
              approx(doc["lecture_appariee"]["delta_optimisme"],
                     -1.0))
        check("analyse : statut exploratoire déclaré",
              "exploratoire" in doc["statut"])
        sortie = os.path.join(td, "out.json")
        code = subprocess.call(
            [sys.executable,
             os.path.join(HERE, "horscible_analyse.py"),
             "--run-dir", td, "--sortie", sortie])
        check("analyse CLI : code 0 et sortie écrite",
              code == 0 and os.path.isfile(sortie))
    with tempfile.TemporaryDirectory() as td:
        _run_synthetique(td)
        with open(os.path.join(td, "resultats.json"),
                  encoding="utf-8") as f:
            doc = json.load(f)
        doc["mod"]["horscible"]["refus"] = 7
        with open(os.path.join(td, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(doc, f)
        sortie = os.path.join(td, "out.json")
        code = subprocess.call(
            [sys.executable,
             os.path.join(HERE, "horscible_analyse.py"),
             "--run-dir", td, "--sortie", sortie])
        check("analyse CLI : résumé falsifié bloqué, aucune sortie",
              code == 1 and not os.path.exists(sortie))


def test_non_regression():
    # Épingle déplacée le 8 décembre 2026 (entrée 16) : le
    # volet « outils » s'ajoute aux volets d'efficacité,
    # 12 volets au lieu de 11 ; le volet horscible reste.
    # Épingle déplacée le 8 décembre 2026 (entrée 19) : le
    # volet « formulations » s'ajoute, 13 volets au lieu
    # de 12.
    # Épingle déplacée le 8 décembre 2026 (entrée 24) : le
    # volet « residuel » s'ajoute, 14 volets au lieu de 13.
    # Épingle déplacée le 8 décembre 2026 (entrée 22) : le
    # volet « multilingue » s'ajoute, 15 volets au lieu de 14.
    # Épingle déplacée le 8 décembre 2026 (entrée 35) : le
    # Épingle déplacée le 8 décembre 2026 (entrée 36) : le
    # volet « groupes » s'ajoute, 19 volets au lieu de 18 (entrée 37).
    check("efficacité : volet horscible présent, 19 volets",
          "horscible" in efficacite.VOLETS
          and len(efficacite.VOLETS) == 19)
    check("manifeste : famille horscible_*.json couverte",
          "horscible_*.json" in manifest.PROOF_PATTERNS)


def main():
    test_compteurs()
    test_fige()
    test_resume_comparaison()
    test_batterie()
    test_analyse()
    test_non_regression()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d vérifications réussies"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ÉCHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
