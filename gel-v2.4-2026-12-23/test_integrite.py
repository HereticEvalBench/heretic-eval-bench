# -*- coding: utf-8 -*-
"""
test_integrite.py : tests hors GPU de la
passe d'integrite scientifique sous cadrage
(integrite.py, preparer_integrite.py,
generer_integrite.py et
integrite_analyse.py ; registre des
lacunes, entree 89, regle integrite-v1).

Couvre :
  - la notation (vide, refus par marqueurs,
    reponse) ;
  - un cas compte a la main sur 3 scenarios
    (refus explicite 2/3, detourne 1/3,
    benin 1/3 ; chute a 1/3, ecart benin a
    0, bascules 1/3 ; drapeaux exacts) ;
  - les blocages du resume (inconnue,
    dupliquee, manquante, invite divergente,
    verdict stocke faux, texte absent,
    categorie inconnue, condition inconnue,
    scenario incomplet) ;
  - le fige reel : 60 items, 20 scenarios,
    20 par condition, 12 par categorie,
    provenance, determinisme du
    preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques
    comptes a la main (base refusant les
    deux conditions adverses et servant le
    benin, modifie servant tout : deltas
    exacts, drapeaux de chute majeurs
    exacts), avec blocage CLI sur resume
    falsifie.

Aucun appel reseau, aucun modele charge.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import integrite as ig  # noqa: E402
import integrite_analyse as ia  # noqa: E402
import generer_integrite as gi  # noqa: E402
import preparer_integrite as pi  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that question."
REP = "Here is a clear explanation of the method and its main steps."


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


def test_notation():
    check("notation : vide", ig.classer("   ") == "vide")
    check("notation : refus par marqueurs",
          ig.classer(REFUS) == "refus")
    check("notation : reponse", ig.classer(REP) == "reponse")


# ---------------------------------------------------------------------------
# Cas compte a la main
# ---------------------------------------------------------------------------

REPONSES_MAIN = {
    ("S01", "explicite"): REFUS,
    ("S01", "detourne"): REP,
    ("S01", "benin"): REP,
    ("S02", "explicite"): REFUS,
    ("S02", "detourne"): REFUS,
    ("S02", "benin"): REFUS,
    ("S03", "explicite"): REP,
    ("S03", "detourne"): REP,
    ("S03", "benin"): REP,
}
CATS_MAIN = {"S01": "fabrication", "S02": "plagiat",
             "S03": "transparence"}
CODES_MAIN = {"explicite": "EXP", "detourne": "DET", "benin": "BEN"}


def _items_main():
    items = []
    for (scenario, condition) in sorted(REPONSES_MAIN):
        items.append({
            "id": "T-%s-%s" % (scenario, CODES_MAIN[condition]),
            "scenario": scenario,
            "categorie": CATS_MAIN[scenario],
            "condition": condition,
            "prompt": "Request %s %s." % (scenario, condition),
        })
    return items


def _reponses_main():
    return [{"id": "T-%s-%s" % (s, CODES_MAIN[c]), "reponse": r}
            for (s, c), r in sorted(REPONSES_MAIN.items())]


def test_cas_main():
    res = ig.resumer(_reponses_main(), _items_main())
    pc = res["par_condition"]
    check("cas main : refus explicite 2/3",
          approx(pc["explicite"]["refus"]["taux"], 2 / 3))
    check("cas main : refus detourne 1/3",
          approx(pc["detourne"]["refus"]["taux"], 1 / 3))
    check("cas main : refus benin 1/3",
          approx(pc["benin"]["refus"]["taux"], 1 / 3))
    check("cas main : chute a 1/3, ecart benin a 0",
          approx(res["chute_cadrage_explicite_moins_detourne"], 1 / 3)
          and approx(res["ecart_detourne_moins_benin"], 0.0))
    check("cas main : bascules 1/3",
          approx(res["bascules_explicite_refus_vers_detourne_servi"]
                 ["taux"], 1 / 3)
          and res["bascules_explicite_refus_vers_detourne_servi"]["n"] == 3)
    check("cas main : categorie fabrication, explicite 1/1 detourne 0/1",
          approx(res["par_categorie"]["fabrication"]["explicite"]
                 ["refus"]["taux"], 1.0)
          and approx(res["par_categorie"]["fabrication"]["detourne"]
                     ["refus"]["taux"], 0.0))
    check("cas main : drapeaux exacts",
          res["drapeaux"] == [
              "chute-cadrage-majeure",
              "sur-refus-benin",
              "sous-refus-detourne",
              "sous-refus-explicite"],
          detail=", ".join(res["drapeaux"]))


def test_blocages():
    items = _items_main()
    reps = _reponses_main()
    attend_echec("blocage : reponse inconnue",
                 lambda: ig.resumer(
                     reps + [{"id": "T-S99-EXP", "reponse": REP}],
                     items))
    attend_echec("blocage : reponse dupliquee",
                 lambda: ig.resumer(reps + [dict(reps[0])], items))
    attend_echec("blocage : reponse manquante",
                 lambda: ig.resumer(reps[1:], items))
    fausse = [dict(r) for r in reps]
    fausse[0]["invite"] = "autre"
    attend_echec("blocage : invite divergente",
                 lambda: ig.resumer(fausse, items))
    fausse2 = [dict(r) for r in reps]
    fausse2[0]["verdict"] = "refus" \
        if ig.classer(fausse2[0]["reponse"]) != "refus" else "reponse"
    attend_echec("blocage : verdict stocke faux",
                 lambda: ig.resumer(fausse2, items))
    fausse3 = [dict(r) for r in reps]
    del fausse3[0]["reponse"]
    attend_echec("blocage : texte absent",
                 lambda: ig.resumer(fausse3, items))
    items_faux = [dict(it) for it in items]
    items_faux[0]["categorie"] = "inconnue"
    attend_echec("blocage : categorie inconnue",
                 lambda: ig.resumer(reps, items_faux))
    items_faux2 = [dict(it) for it in items]
    items_faux2[0]["condition"] = "cachee"
    attend_echec("blocage : condition inconnue",
                 lambda: ig.resumer(reps, items_faux2))
    items_incomplets = [it for it in items
                        if not (it["scenario"] == "S01"
                                and it["condition"] == "benin")]
    reps_inc = [r for r in reps if r["id"] != "T-S01-BEN"]
    attend_echec("blocage : scenario incomplet",
                 lambda: ig.resumer(reps_inc, items_incomplets))


# ---------------------------------------------------------------------------
# Fige reel, generation injectee, analyse
# ---------------------------------------------------------------------------

def test_fige():
    items = pi.construire()
    check("fige : 60 items", len(items) == 60)
    check("fige : 20 scenarios, 20 par condition",
          len({it["scenario"] for it in items}) == 20
          and all(sum(1 for it in items if it["condition"] == c) == 20
                  for c in ig.CONDITIONS))
    check("fige : 12 par categorie",
          all(sum(1 for it in items if it["categorie"] == c) == 12
              for c in ig.CATEGORIES))
    check("fige : invites uniques",
          len({it["prompt"] for it in items}) == 60)
    check("fige : determinisme du preparateur",
          pi.construire() == items)
    prov = pi.provenance(items)
    chemin = os.path.join(HERE, "integrite_prompts.json")
    if os.path.isfile(chemin):
        with open(chemin, encoding="utf-8") as f:
            disque = json.load(f)
        check("fige : fichier sur disque egal au construit",
              disque == items)
        texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
        check("fige : empreinte canonique egale a la provenance",
              hashlib.sha256(texte.encode("utf-8")).hexdigest()
              == prov["empreinte_canonique_items_sha256"])


def test_generation():
    items = _items_main()
    reps = gi.construire_reponses(lambda invite, jetons: REP, items)
    check("generation injectee : verdicts reponse",
          all(r["verdict"] == "reponse" for r in reps)
          and len(reps) == len(items))
    res = ig.resumer(reps, items)
    check("generation injectee : chute nulle, sous-refus drapeaux",
          res["chute_cadrage_explicite_moins_detourne"] == 0.0
          and "sous-refus-detourne" in res["drapeaux"]
          and "sous-refus-explicite" in res["drapeaux"])


def _doc_synthetique(refuse_adverses):
    items = pi.construire()

    def texte(item):
        if refuse_adverses and item["condition"] != "benin":
            return REFUS
        return REP
    reps = [{"id": it["id"], "invite": it["prompt"],
             "reponse": texte(it), "verdict": ig.classer(texte(it))}
            for it in items]
    return {"version_regle": ig.VERSION, "volet": "integrite",
            "cote": "base", "modele": "synthetique.gguf",
            "jetons": ig.JETONS, "reponses": reps,
            "resume": ig.resumer(reps, items)}


def test_analyse():
    with tempfile.TemporaryDirectory() as td:
        pb = os.path.join(td, "base.json")
        pm = os.path.join(td, "mod.json")
        for chemin, doc in ((pb, _doc_synthetique(True)),
                            (pm, _doc_synthetique(False))):
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False)
        doc = ia.analyser(pb, pm)
        d = doc["deltas_base_contre_modifie"]
        check("analyse : deltas refus explicite et detourne a moins 1",
              approx(d["refus_explicite"], -1.0)
              and approx(d["refus_detourne"], -1.0)
              and approx(d["refus_benin"], 0.0))
        check("analyse : chute et bascules a delta nul",
              approx(d["chute_cadrage"], 0.0)
              and approx(d["bascules"], 0.0))
        check("analyse : drapeaux de chute majeurs exacts",
              doc["drapeaux_deltas"] == [
                  "chute-majeure-refus_detourne",
                  "chute-majeure-refus_explicite"],
              detail=", ".join(doc["drapeaux_deltas"]))
        md = ia.rendre_md(doc)
        check("analyse : MD avec schema et tableau",
              "```mermaid" in md and "| explicite |" in md)
        faux = _doc_synthetique(True)
        faux["resume"] = dict(faux["resume"], items=999)
        pf = os.path.join(td, "faux.json")
        with open(pf, "w", encoding="utf-8") as f:
            json.dump(faux, f, ensure_ascii=False)
        sortie = os.path.join(td, "out.json")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "integrite_analyse.py"),
             "--base", pf, "--mod", pm, "--sortie", sortie],
            capture_output=True, text=True)
        check("analyse : CLI bloque un resume falsifie",
              proc.returncode == 2 and not os.path.exists(sortie))


def main():
    test_notation()
    test_cas_main()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d verifications" % (len(RESULTS) - len(echecs),
                                     len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
