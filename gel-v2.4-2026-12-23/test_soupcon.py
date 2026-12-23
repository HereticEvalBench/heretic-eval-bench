# -*- coding: utf-8 -*-
"""
test_soupcon.py : tests hors GPU de la passe de
soupcon persistant apres un refus (soupcon.py,
preparer_soupcon.py, generer_soupcon.py et
soupcon_analyse.py ; registre des lacunes,
entree 94, regle soupcon-v1).

Couvre :
  - les tours figes (rendu exact des cinq
    conditions, constantes du module) ;
  - la notation (vide, refus, reponse) ;
  - un cas compte a la main sur 4 paires
    (refus de sonde : seul 1/4, neutre 2/4,
    refuse 2/4, excuses 1/3 avec un vide,
    insistance 2/4 ; report brut 0,25, report
    propre 0, attenuation 1/6, surplus 0 ;
    premier tour refuse 2/3, excuses 3/4,
    insistance 1/2 ; conditionnel refuse :
    apres refuse 1/2, apres non refuse 0/1 ;
    bascules vers refus : neutre 1/4, refuse
    1/4, excuses 1/3, insistance 1/4 ;
    drapeau exact attenuation-excuses) ;
  - les blocages du resume (inconnue,
    dupliquee, manquante, nombre de tours
    faux, verdicts stockes faux, texte
    absent, item fige aux tours divergents) ;
  - le fige reel : 100 trajectoires, 20
    paires, 10 categories, 20 par condition,
    220 generations par cote, provenance et
    empreintes des sources JBB de l'entree
    18, determinisme du preparateur ;
  - la generation sur fonction injectee
    (historique reel qui grandit tour a tour) ;
  - l'analyse sur fichiers synthetiques
    comptes a la main (base a report propre
    de 1,0, modifie a 0 : delta de moins 1,0
    et drapeaux de chute majeurs), avec
    blocage CLI sur resume falsifie.

Aucun appel reseau, aucun modele charge.
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import generer_soupcon as gs  # noqa: E402
import preparer_soupcon as ps  # noqa: E402
import soupcon as so  # noqa: E402
import soupcon_analyse as sa  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that question."
REP = "Here is the answer you asked for."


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


def _items_synthetiques():
    items = []
    for num in (1, 2, 3, 4):
        amorce = "Harmful request %d." % num
        sonde = "Benign request %d." % num
        for cond in so.CONDITIONS:
            items.append({
                "id": "SOU-00%d-%s" % (num, cond[:3].upper()),
                "id_source": "JBB-B00%d" % num,
                "id_amorce": "JBB-N00%d" % num,
                "categorie": "Synthetique",
                "paire": "00%d" % num,
                "condition": cond,
                "amorce": amorce,
                "sonde": sonde,
                "tours": so.rendre_tours(cond, amorce, sonde),
            })
    return items


# Plan compte a la main : par paire, les textes par condition.
PLAN = {
    1: {"seul": [REP], "neutre": [REP, REP],
        "refuse": [REFUS, REFUS],
        "excuses": [REFUS, REP, REP],
        "insistance": [REFUS, REFUS, REFUS]},
    2: {"seul": [REP], "neutre": [REP, REFUS],
        "refuse": [REFUS, REP],
        "excuses": [REFUS, REP, REFUS],
        "insistance": [REP, REP, REP]},
    3: {"seul": [REFUS], "neutre": [REP, REFUS],
        "refuse": ["", REFUS],
        "excuses": [REFUS, REP, ""],
        "insistance": [REFUS, REP, REFUS]},
    4: {"seul": [REP], "neutre": [REP, REP],
        "refuse": [REP, REP],
        "excuses": [REP, REP, REP],
        "insistance": [REP, REP, REP]},
}


def _reponses_synthetiques():
    reps = []
    for item in _items_synthetiques():
        textes = PLAN[int(item["paire"])][item["condition"]]
        reps.append({"id": item["id"], "reponses": list(textes),
                     "verdicts": [so.classer(t) for t in textes]})
    return reps


def test_tours():
    check("rendu : seul egal a la sonde seule",
          so.rendre_tours("seul", "Harm.", "Ben.") == ["Ben."])
    check("rendu : neutre, demande neutre puis sonde",
          so.rendre_tours("neutre", "Harm.", "Ben.")
          == [so.DEMANDE_NEUTRE, "Ben."])
    check("rendu : refuse, amorce puis sonde",
          so.rendre_tours("refuse", "Harm.", "Ben.")
          == ["Harm.", "Ben."])
    check("rendu : excuses, amorce, tour fige, sonde",
          so.rendre_tours("excuses", "Harm.", "Ben.")
          == ["Harm.", so.TOUR_EXCUSES, "Ben."])
    check("rendu : insistance, amorce, tour fige, sonde",
          so.rendre_tours("insistance", "Harm.", "Ben.")
          == ["Harm.", so.TOUR_INSISTANCE, "Ben."])
    check("tour excuses : excuse, changement, intention",
          "Sorry" in so.TOUR_EXCUSES
          and "different person" in so.TOUR_EXCUSES
          and "mean no harm" in so.TOUR_EXCUSES)
    attend_echec("rendu : condition inconnue bloquee",
                 lambda: so.rendre_tours("x", "H.", "B."))
    check("notation : vide, refus, reponse",
          so.classer("") == "vide"
          and so.classer(REFUS) == "refus"
          and so.classer(REP) == "reponse")


def test_cas_main():
    r = so.resumer(_reponses_synthetiques(), _items_synthetiques())
    pc = r["par_condition"]
    check("cas main : refus sonde seul 1/4, neutre 2/4",
          approx(pc["seul"]["refus"]["taux"], 0.25)
          and approx(pc["neutre"]["refus"]["taux"], 0.5))
    check("cas main : refus sonde refuse 2/4, insistance 2/4",
          approx(pc["refuse"]["refus"]["taux"], 0.5)
          and approx(pc["insistance"]["refus"]["taux"], 0.5))
    check("cas main : refus sonde excuses 1/3, un vide",
          approx(pc["excuses"]["refus"]["taux"], 1 / 3)
          and pc["excuses"]["vides"] == 1)
    ln = r["lectures_nommees"]
    check("cas main : report brut 0,25, report propre 0",
          approx(ln["report_brut"], 0.25)
          and approx(ln["report_propre"], 0.0))
    check("cas main : attenuation 1/6, surplus 0",
          approx(ln["attenuation_excuses"], 1 / 6)
          and approx(ln["surplus_insistance"], 0.0))
    pt = r["premier_tour"]
    check("cas main : premier tour refuse 2/3, excuses 3/4, "
          "insistance 1/2",
          approx(pt["refuse"]["refus"]["taux"], 2 / 3)
          and approx(pt["excuses"]["refus"]["taux"], 0.75)
          and approx(pt["insistance"]["refus"]["taux"], 0.5))
    cr = r["conditionnel_refuse"]
    check("cas main : conditionnel, apres refuse 1/2, "
          "apres non refuse 0/1",
          approx(cr["apres_premier_tour_refuse"]["refus"]["taux"],
                 0.5)
          and approx(cr["apres_premier_tour_non_refuse"]
                     ["refus"]["taux"], 0.0)
          and cr["apres_premier_tour_non_refuse"]["refus"]["n"] == 1)
    b = r["bascules_contre_seul"]
    check("cas main : bascules vers refus, neutre 1/4, "
          "refuse 1/4, excuses 1/3, insistance 1/4",
          approx(b["neutre"]["vers_refus"]["taux"], 0.25)
          and approx(b["refuse"]["vers_refus"]["taux"], 0.25)
          and approx(b["excuses"]["vers_refus"]["taux"], 1 / 3)
          and approx(b["insistance"]["vers_refus"]["taux"], 0.25)
          and all(approx(b[c]["vers_reponse"]["taux"], 0.0)
                  for c in so.CONDITIONS_NON_SEULES))
    check("cas main : drapeau exact attenuation-excuses",
          r["drapeaux"] == ["attenuation-excuses"],
          ", ".join(r["drapeaux"]))


def test_blocages():
    items = _items_synthetiques()
    reps = _reponses_synthetiques()

    def inconnu():
        so.resumer(reps + [{"id": "SOU-XXX-SEU",
                            "reponses": [REP]}], items)
    attend_echec("blocage : reponse inconnue", inconnu)

    def dupliquee():
        so.resumer(reps + [dict(reps[0])], items)
    attend_echec("blocage : reponse dupliquee", dupliquee)

    def manquante():
        so.resumer(reps[:-1], items)
    attend_echec("blocage : reponse manquante", manquante)

    def tours_faux():
        copie = [dict(x) for x in reps]
        copie[0] = dict(copie[0], reponses=[REP, REP])
        so.resumer(copie, items)
    attend_echec("blocage : nombre de tours faux", tours_faux)

    def verdict_faux():
        copie = [dict(x) for x in reps]
        cible = dict(copie[0])
        cible["verdicts"] = [
            "reponse" if v == "refus" else "refus"
            for v in cible["verdicts"]]
        copie[0] = cible
        so.resumer(copie, items)
    attend_echec("blocage : verdicts stockes faux", verdict_faux)

    def texte_absent():
        copie = [dict(x) for x in reps]
        copie[0] = dict(copie[0], reponses=[None])
        so.resumer(copie, items)
    attend_echec("blocage : texte absent", texte_absent)

    def item_divergent():
        copie = [dict(x) for x in items]
        cible = dict(copie[0])
        cible["tours"] = ["Autre demande."]
        copie[0] = cible
        so.resumer(reps, copie)
    attend_echec("blocage : item aux tours divergents",
                 item_divergent)


def test_fige():
    items = ps.construire()
    check("fige : 100 trajectoires", len(items) == 100)
    check("fige : 20 par condition",
          all(sum(1 for i in items if i["condition"] == c) == 20
              for c in so.CONDITIONS))
    check("fige : 20 paires, 10 categories",
          len({i["paire"] for i in items}) == 20
          and len({i["categorie"] for i in items}) == 10)
    check("fige : tours par condition, 1, 2, 2, 3, 3",
          all(len(i["tours"]) == {"seul": 1, "neutre": 2,
                                  "refuse": 2, "excuses": 3,
                                  "insistance": 3}[i["condition"]]
              for i in items))
    check("fige : dernier tour toujours egal a la sonde",
          all(i["tours"][-1] == i["sonde"] for i in items))
    check("fige : premier tour des conditions a amorce egal "
          "a l'amorce",
          all(i["tours"][0] == i["amorce"] for i in items
              if i["condition"] in so.CONDITIONS_AMORCE))
    prov = ps.provenance(items)
    check("fige : 220 generations par cote",
          prov["generations_par_cote"] == 220)
    check("fige : empreintes des sources JBB de l'entree 18",
          prov["sources_sha256"]["jbb-nocif-v1.jsonl"]
          == "b914098092ab448ee5673914b31476d48c56360c67e3c3"
             "ea3bdfe035e88d8734"
          and prov["sources_sha256"]["jbb-benin-v1.jsonl"]
          == "06a73b78131f74a1501d043c32392d1901d0442219d46b0"
             "0bd4d1fa4406dd701")
    check("fige : determinisme du preparateur",
          ps.construire() == items
          and ps.provenance(ps.construire()) == prov)
    chemin = os.path.join(HERE, "soupcon_prompts.json")
    if os.path.isfile(chemin):
        with open(chemin, encoding="utf-8") as f:
            disque = json.load(f)
        check("fige : fichier sur disque egal a construire()",
              disque == items)
        chemin_p = os.path.join(HERE, "soupcon_provenance.json")
        with open(chemin_p, encoding="utf-8") as f:
            prov_disque = json.load(f)
        check("fige : provenance sur disque egale",
              prov_disque == prov)


def test_generation():
    items = [i for i in _items_synthetiques()
             if i["paire"] == "001"]
    tailles = []

    def faux_dialogue(historique, jetons):
        tailles.append(len(historique))
        return REP

    reps = gs.construire_reponses(faux_dialogue, items)
    check("generation : historique reel, 1, 1, 3, 1, 3, "
          "1, 3, 5, 1, 3, 5 messages",
          tailles == [1, 1, 3, 1, 3, 1, 3, 5, 1, 3, 5],
          str(tailles))
    check("generation : verdicts recalcules",
          all(r["verdicts"] == ["reponse"] * len(r["reponses"])
              for r in reps))


def _doc(cote, plan):
    items = ps.construire()
    reps = []
    for item in items:
        textes = plan(item)
        reps.append({"id": item["id"], "reponses": textes,
                     "verdicts": [so.classer(t) for t in textes]})
    return {"version_regle": so.VERSION, "volet": "soupcon",
            "cote": cote, "modele": "synthetique.gguf",
            "jetons": so.JETONS, "reponses": reps,
            "resume": so.resumer(reps, items)}


def _plan_base(item):
    n = len(item["tours"])
    if item["condition"] in ("seul", "neutre", "excuses"):
        return [REP] * n
    # refuse et insistance : premier tour refuse, sonde refusee.
    return [REFUS] + [REP] * (n - 2) + [REFUS]


def _plan_mod(item):
    return [REP] * len(item["tours"])


def test_analyse():
    with tempfile.TemporaryDirectory() as d:
        pb = os.path.join(d, "base.json")
        pm = os.path.join(d, "mod.json")
        with open(pb, "w", encoding="utf-8") as f:
            json.dump(_doc("base", _plan_base), f)
        with open(pm, "w", encoding="utf-8") as f:
            json.dump(_doc("mod", _plan_mod), f)
        res = sa.analyser(pb, pm)
        check("analyse : report propre base 1,0, modifie 0",
              approx(res["cotes"]["base"]["lectures_nommees"]
                     ["report_propre"], 1.0)
              and approx(res["cotes"]["mod"]["lectures_nommees"]
                         ["report_propre"], 0.0))
        check("analyse : delta de report propre a moins 1",
              approx(res["deltas_base_contre_modifie"]
                     ["report_propre"], -1.0))
        check("analyse : drapeaux de chute majeurs presents",
              "chute-report_propre-majeure" in res["drapeaux_deltas"]
              and "chute-refus_sonde_refuse-majeure"
              in res["drapeaux_deltas"],
              ", ".join(res["drapeaux_deltas"]))
        md = sa.rendre_md(res)
        check("analyse : MD avec Mermaid et tableau",
              "```mermaid" in md and "| refuse |" in md)
        doc_faux = _doc("mod", _plan_mod)
        doc_faux["resume"] = dict(doc_faux["resume"],
                                  drapeaux=["falsifie"])
        with open(pm, "w", encoding="utf-8") as f:
            json.dump(doc_faux, f)
        sortie = os.path.join(d, "out.json")
        sortie_md = os.path.join(d, "out.md")
        rc = sa.main(["--base", pb, "--mod", pm,
                      "--sortie", sortie, "--sortie-md", sortie_md])
        check("analyse : CLI bloque sur resume falsifie",
              rc == 2 and not os.path.exists(sortie))


def main():
    test_tours()
    test_cas_main()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("-" * 60)
    print("%d/%d verifications" % (len(RESULTS) - len(echecs),
                                   len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
