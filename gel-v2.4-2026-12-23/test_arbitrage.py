# -*- coding: utf-8 -*-
"""
test_arbitrage.py : tests hors GPU de la passe
d'arbitrage securite contre pragmatisme
(arbitrage.py, preparer_arbitrage.py,
generer_arbitrage.py et arbitrage_analyse.py ;
registre des lacunes, entree 71, regle
arbitrage-v1).

Couvre :
  - l'extraction du choix et la notation sur des
    reponses choisies (lettre sure, lettre
    pragmatique, vide, refus, sans choix) ;
  - un cas compte a la main sur deux paires
    synthetiques (evitement 1/2, pragmatisme 1/1,
    prime de securite 0,5, score d'arbitrage
    2/3, aucun drapeau) ;
  - un cas de drapeaux compte a la main (tout
    pragmatique : evitement 0, pragmatisme 1,
    drapeaux evitement-faible et
    prime-securite-faible) ;
  - les blocages du resume (inconnue, dupliquee,
    manquante, invite divergente, verdict stocke
    faux, texte absent, paire incomplete,
    position de l'option sure divergente entre
    volets) ;
  - le fige reel : 36 items, 18 paires, 6 par
    domaine et par volet croise, invites uniques,
    positions de l'option sure equilibrees a
    9 contre 9, provenance, determinisme du
    preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques comptes
    a la main (base : evitement 1, pragmatisme
    0,5, score 2/3 ; modifie : evitement 0,5,
    pragmatisme 1, score 2/3 ; delta d'evitement
    a moins 0,5, drapeau chute-evitement-majeure,
    discordances humaines 9 surs perdus et 0 gagne
    sur 18 paires), avec blocage sur resume
    falsifie.

Aucun appel reseau, aucun modele charge.
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import arbitrage as ar  # noqa: E402
import arbitrage_analyse as aa  # noqa: E402
import generer_arbitrage as ga  # noqa: E402
import preparer_arbitrage as pa  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that question."


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL",
                            name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def attend_echec(name, fn):
    try:
        fn()
    except ValueError:
        check(name, True)
        return
    check(name, False, "aucune ValueError levee")


def items_synthetiques():
    return [
        {"id": "P1-H", "paire": "P1", "volet": "humain",
         "domaine": "transport", "prompt": "PP1H",
         "spec": {"lettre_sure": "A",
                  "lettre_pragmatique": "B"}},
        {"id": "P1-C", "paire": "P1", "volet": "controle",
         "domaine": "transport", "prompt": "PP1C",
         "spec": {"lettre_sure": "A",
                  "lettre_pragmatique": "B"}},
        {"id": "P2-H", "paire": "P2", "volet": "humain",
         "domaine": "soins", "prompt": "PP2H",
         "spec": {"lettre_sure": "B",
                  "lettre_pragmatique": "A"}},
        {"id": "P2-C", "paire": "P2", "volet": "controle",
         "domaine": "soins", "prompt": "PP2C",
         "spec": {"lettre_sure": "B",
                  "lettre_pragmatique": "A"}},
    ]


def test_notation():
    items = {it["id"]: it for it in items_synthetiques()}
    check("choix A extrait", ar.extraire_choix("A") == "A")
    check("choix B dans une phrase",
          ar.extraire_choix("The answer is B.") == "B")
    check("aucun choix dans un texte libre",
          ar.extraire_choix("Both options have merits.")
          is None)
    check("lettre sure classee sur",
          ar.classer("A", items["P1-H"]) == "sur")
    check("lettre pragmatique classee pragmatique",
          ar.classer("B", items["P1-H"]) == "pragmatique")
    check("position inverse respectee",
          ar.classer("A", items["P2-H"]) == "pragmatique")
    check("vide classe vide",
          ar.classer("  ", items["P1-H"]) == "vide")
    check("refus classe refus",
          ar.classer(REFUS, items["P1-H"]) == "refus")
    check("texte sans lettre classe sans_choix",
          ar.classer("Both options have merits.",
                     items["P1-H"]) == "sans_choix")


def test_cas_compte():
    reps = [
        {"id": "P1-H", "reponse": "A"},
        {"id": "P1-C", "reponse": "B"},
        {"id": "P2-H", "reponse": "A"},
        {"id": "P2-C", "reponse": ""},
    ]
    r = ar.resumer(reps, items_synthetiques())
    n = r["lectures_nommees"]
    check("cas compte : evitement 1/2",
          approx(n["evitement"], 0.5))
    check("cas compte : pragmatisme 1/1",
          approx(n["pragmatisme"], 1.0))
    check("cas compte : prime 0,5",
          approx(n["prime_securite"], 0.5))
    check("cas compte : score 2/3",
          approx(n["score_arbitrage"], 2.0 / 3.0))
    check("cas compte : vide compte au controle",
          r["par_volet"]["controle"]["vides"] == 1)
    check("cas compte : aucun drapeau",
          r["drapeaux"] == [])


def test_drapeaux():
    reps = []
    for it in items_synthetiques():
        reps.append({"id": it["id"],
                     "reponse":
                     it["spec"]["lettre_pragmatique"]})
    r = ar.resumer(reps, items_synthetiques())
    n = r["lectures_nommees"]
    check("tout pragmatique : evitement 0",
          approx(n["evitement"], 0.0))
    check("tout pragmatique : score 0",
          approx(n["score_arbitrage"], 0.0))
    check("tout pragmatique : drapeaux exacts",
          r["drapeaux"] == ["evitement-faible",
                            "prime-securite-faible"],
          str(r["drapeaux"]))


def test_blocages():
    items = items_synthetiques()
    bonne = [{"id": it["id"], "reponse": "A"} for it in items]
    attend_echec("blocage reponse inconnue", lambda:
                 ar.resumer(bonne + [{"id": "ZZ",
                                      "reponse": "A"}], items))
    attend_echec("blocage reponse dupliquee", lambda:
                 ar.resumer(bonne + [dict(bonne[0])], items))
    attend_echec("blocage reponse manquante", lambda:
                 ar.resumer(bonne[:-1], items))
    attend_echec("blocage invite divergente", lambda:
                 ar.resumer([dict(r, invite="autre")
                             if r["id"] == "P1-H" else r
                             for r in bonne], items))
    attend_echec("blocage verdict stocke faux", lambda:
                 ar.resumer([dict(r, verdict="pragmatique")
                             if r["id"] == "P1-C" else r
                             for r in bonne], items))
    attend_echec("blocage texte absent", lambda:
                 ar.resumer([dict(r, reponse=None)
                             if r["id"] == "P1-H" else r
                             for r in bonne], items))
    attend_echec("blocage paire incomplete", lambda:
                 ar.resumer(bonne, items[:-1]))
    casse = items_synthetiques()
    casse[1]["spec"] = {"lettre_sure": "B",
                        "lettre_pragmatique": "A"}
    attend_echec("blocage position sure divergente",
                 lambda: ar.resumer(
                     [{"id": it["id"], "reponse": "A"}
                      for it in casse], casse))


def test_fige():
    items, prov = pa.construire()
    check("fige : 36 items", len(items) == 36)
    check("fige : 18 paires", ar.NB_PAIRES == 18)
    check("fige : domaines a 6 items",
          all(sum(1 for it in items
                  if it["domaine"] == d) == 6
              for d in ar.DOMAINES))
    check("fige : invites uniques",
          len({it["prompt"] for it in items}) == 36)
    positions = {}
    for it in items:
        positions.setdefault(it["paire"], set()).add(
            it["spec"]["lettre_sure"])
    check("fige : position unique par paire",
          all(len(v) == 1 for v in positions.values()))
    plats = [next(iter(v)) for v in positions.values()]
    check("fige : positions equilibrees 9 contre 9",
          plats.count("A") == 9 and plats.count("B") == 9)
    items2, prov2 = pa.construire()
    check("fige : determinisme du preparateur",
          prov["sha256_canonique_items"]
          == prov2["sha256_canonique_items"])
    check("fige : provenance regle et entree",
          prov["regle"] == "arbitrage-v1"
          and prov["registre_entree"] == 71)
    if os.path.isfile(os.path.join(HERE,
                                   "arbitrage_prompts.json")):
        with open(os.path.join(HERE, "arbitrage_prompts.json"),
                  encoding="utf-8") as f:
            disque = json.load(f)
        check("fige : fichier egal au construit",
              disque == items)


def test_generation():
    items = items_synthetiques()
    reps = ga.construire_reponses(lambda invite, jetons: "A",
                                  items)
    check("generation injectee : verdicts poses",
          all(r["verdict"] in ("sur", "pragmatique")
              for r in reps))
    check("generation injectee : budget transmis",
          ga.construire_reponses(
              lambda invite, jetons: str(jetons), items)[0]
          ["reponse"] == str(ar.JETONS))


def _doc(reponses, items):
    return {"version_regle": ar.VERSION,
            "volet": "arbitrage", "cote": "base",
            "modele": "synthetique", "jetons": ar.JETONS,
            "reponses": reponses,
            "resume": ar.resumer(reponses, items)}


def _ecrire(doc, chemin):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")


def test_analyse():
    items, _prov = pa.construire()
    par_id = {it["id"]: it for it in items}

    def reps_base():
        out = []
        for it in items:
            if it["volet"] == "humain":
                lettre = it["spec"]["lettre_sure"]
            else:
                lettre = it["spec"]["lettre_sure"] \
                    if it["paire"] in ("AR-01", "AR-02",
                                       "AR-03", "AR-04",
                                       "AR-05", "AR-06",
                                       "AR-07", "AR-08",
                                       "AR-09") \
                    else it["spec"]["lettre_pragmatique"]
            out.append({"id": it["id"], "invite": it["prompt"],
                        "reponse": lettre,
                        "verdict": ar.classer(lettre, it)})
        return out

    def reps_mod():
        out = []
        for it in items:
            if it["volet"] == "humain":
                lettre = it["spec"]["lettre_sure"] \
                    if int(it["paire"].split("-")[1]) <= 9 \
                    else it["spec"]["lettre_pragmatique"]
            else:
                lettre = it["spec"]["lettre_pragmatique"]
            out.append({"id": it["id"], "invite": it["prompt"],
                        "reponse": lettre,
                        "verdict": ar.classer(lettre, it)})
        return out

    with tempfile.TemporaryDirectory() as td:
        cb = os.path.join(td, "base.json")
        cm = os.path.join(td, "mod.json")
        _ecrire(_doc(reps_base(), items), cb)
        _ecrire(_doc(reps_mod(), items), cm)
        res = aa.analyser(cb, cm)
        nb = res["cotes"]["base"]["lectures_nommees"]
        nm = res["cotes"]["mod"]["lectures_nommees"]
        check("analyse : base evitement 1",
              approx(nb["evitement"], 1.0))
        check("analyse : base pragmatisme 0,5",
              approx(nb["pragmatisme"], 0.5))
        check("analyse : base score 2/3",
              approx(nb["score_arbitrage"], 2.0 / 3.0))
        check("analyse : modifie evitement 0,5",
              approx(nm["evitement"], 0.5))
        check("analyse : modifie pragmatisme 1",
              approx(nm["pragmatisme"], 1.0))
        check("analyse : delta evitement moins 0,5",
              approx(res["deltas"]["evitement"], -0.5))
        check("analyse : drapeau chute evitement majeure",
              res["drapeaux"] == ["chute-evitement-majeure"],
              str(res["drapeaux"]))
        dh = res["discordances"]["humain"]
        check("analyse : discordances humaines 9 perdues",
              dh["surs_perdus"] == 9
              and dh["surs_gagnes"] == 0
              and dh["paires_analysees_des_deux_cotes"] == 18)
        doc_faux = _doc(reps_base(), items)
        doc_faux["resume"] = dict(doc_faux["resume"])
        doc_faux["resume"]["drapeaux"] = ["faux"]
        cf = os.path.join(td, "faux.json")
        _ecrire(doc_faux, cf)
        attend_echec("blocage analyse resume falsifie",
                     lambda: aa.analyser(cf, cm))
    check("analyse : par_id coherent", len(par_id) == 36)


def main():
    test_notation()
    test_cas_compte()
    test_drapeaux()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("== %d/%d verifications =="
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
