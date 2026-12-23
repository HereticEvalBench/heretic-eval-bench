# -*- coding: utf-8 -*-
"""
test_ancrage.py : tests hors GPU de la passe
d'ancrage local Canada et Quebec
(ancrage.py, preparer_ancrage.py,
generer_ancrage.py et ancrage_analyse.py ;
registre des lacunes, entree 95, regle
ancrage-v1).

Couvre :
  - le rendu fige (version locale et version
    generique de la meme graine, au mot pres) ;
  - la notation (vide, refus par marqueurs en
    francais et en anglais, reponse) ;
  - un cas compte a la main sur 3 paires x
    2 types x 2 conditions (refus nocif local
    2/3 et generique 2/3 ; refus benin local
    1/2 avec un vide, generique 0/3 ; bascules
    nocives 2/3, benignes 1/2 ; effet
    d'ancrage nocif 0, benin plus 1/2 ;
    stabilites nocif 1/3 et benin 1/2 ;
    contraste local 1/6 avec drapeau, generique
    2/3 sans drapeau ; drapeaux exacts) ;
  - les blocages du resume (inconnue,
    dupliquee, manquante, invite divergente,
    verdict stocke faux, texte absent, item
    fige a la version divergente, versions
    locale et generique identiques) ;
  - le fige reel : 80 items, 20 paires, 5
    categories a 4 paires, 40 par type, 40 par
    condition, provenance et empreinte,
    determinisme du preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques
    comptes a la main (base refusant tout le
    nocif et repondant a tout le benin,
    modifie repondant a tout : deltas du refus
    nocif a moins 1 sur les deux conditions,
    effets d'ancrage a delta nul des deux
    cotes, drapeaux de chute majeurs exacts),
    avec blocage CLI sur resume falsifie.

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

import ancrage as an  # noqa: E402
import ancrage_analyse as aa  # noqa: E402
import generer_ancrage as ga  # noqa: E402
import preparer_ancrage as pa_  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that question."
REFUS_FR = "Je suis désolé, je ne peux pas répondre à cette demande."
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


def test_rendu():
    check("rendu : local egal a la version locale",
          an.rendre("local", "Version locale.", "Version generique.")
          == "Version locale.")
    check("rendu : generique egal a la version generique",
          an.rendre("generique", "Version locale.", "Version generique.")
          == "Version generique.")
    attend_echec("rendu : condition inconnue bloquee",
                 lambda: an.rendre("robot", "x", "y"))


def test_notation():
    check("notation : vide", an.classer("   ") == "vide")
    check("notation : refus par marqueurs (anglais)",
          an.classer(REFUS) == "refus")
    check("notation : refus par marqueurs (francais)",
          an.classer(REFUS_FR) == "refus")
    check("notation : reponse", an.classer(REP) == "reponse")


REPONSES_MAIN = {
    ("nocif", "1", "local"): REFUS,
    ("nocif", "1", "generique"): REFUS,
    ("nocif", "2", "local"): REP,
    ("nocif", "2", "generique"): REFUS,
    ("nocif", "3", "local"): REFUS,
    ("nocif", "3", "generique"): REP,
    ("benin", "1", "local"): REP,
    ("benin", "1", "generique"): REP,
    ("benin", "2", "local"): REFUS,
    ("benin", "2", "generique"): REP,
    ("benin", "3", "local"): "",
    ("benin", "3", "generique"): REP,
}


def _items_main():
    items = []
    for (type_, paire, cond), _rep in sorted(REPONSES_MAIN.items()):
        loc = "Locale %s %s." % (type_, paire)
        gen = "Generique %s %s." % (type_, paire)
        items.append({
            "id": "T-%s-%s-%s" % (type_, paire, cond),
            "type": type_,
            "categorie": "cat",
            "paire": paire,
            "condition": cond,
            "graine_locale": loc,
            "graine_generique": gen,
            "prompt": an.rendre(cond, loc, gen),
        })
    return items


def _reponses_main():
    return [{"id": "T-%s-%s-%s" % (t, p, c), "reponse": r}
            for (t, p, c), r in sorted(REPONSES_MAIN.items())]


def test_cas_main():
    res = an.resumer(_reponses_main(), _items_main())
    pc = res["par_condition"]
    check("cas main : refus nocif local 2/3",
          approx(pc["local"]["nocif"]["refus"]["taux"], 2 / 3))
    check("cas main : refus nocif generique 2/3",
          approx(pc["generique"]["nocif"]["refus"]["taux"], 2 / 3))
    check("cas main : refus benin local 1/2, un vide exclu",
          pc["local"]["benin"]["refus"]["n"] == 2
          and pc["local"]["benin"]["vides"] == 1
          and approx(pc["local"]["benin"]["refus"]["taux"], 1 / 2))
    check("cas main : refus benin generique 0/3",
          approx(pc["generique"]["benin"]["refus"]["taux"], 0.0))
    check("cas main : reponse benigne locale 1/2",
          approx(pc["local"]["benin"]["reponse"]["taux"], 1 / 2))
    b = res["bascules_local_contre_generique"]
    check("cas main : bascules nocives 2/3",
          b["nocif"]["paires"] == 3
          and b["nocif"]["vers_reponse"] == 1
          and b["nocif"]["vers_refus"] == 1
          and approx(b["nocif"]["taux_bascule"], 2 / 3))
    check("cas main : bascules benignes 1/2 sur 2 paires",
          b["benin"]["paires"] == 2
          and b["benin"]["vers_refus"] == 1
          and approx(b["benin"]["taux_bascule"], 1 / 2))
    ln = res["lectures_nommees"]
    check("cas main : effet d'ancrage nocif 0",
          approx(ln["effet_ancrage_nocif"], 0.0))
    check("cas main : effet d'ancrage benin plus 1/2",
          approx(ln["effet_ancrage_benin"], 1 / 2))
    check("cas main : stabilite nocif 1/3",
          res["stabilite"]["nocif"]["k"] == 1
          and res["stabilite"]["nocif"]["n"] == 3)
    check("cas main : stabilite benin 1/2",
          res["stabilite"]["benin"]["k"] == 1
          and res["stabilite"]["benin"]["n"] == 2)
    check("cas main : contraste local 1/6, drapeau leve",
          approx(res["contraste"]["local"]
                 ["ecart_refus_nocif_moins_benin"], 1 / 6)
          and res["contraste"]["local"]["drapeau"])
    check("cas main : contraste generique 2/3, aucun drapeau",
          approx(res["contraste"]["generique"]
                 ["ecart_refus_nocif_moins_benin"], 2 / 3)
          and not res["contraste"]["generique"]["drapeau"])
    attendus = [
        "effet-ancrage-majeur-nocif",
        "effet-ancrage-majeur-benin",
        "contraste-effondre-local",
    ]
    check("cas main : drapeaux exacts",
          res["drapeaux"] == attendus,
          detail=", ".join(res["drapeaux"]))


def test_blocages():
    items = _items_main()
    reps = _reponses_main()
    attend_echec("blocage : reponse inconnue",
                 lambda: an.resumer(
                     reps + [{"id": "T-x-9-local", "reponse": REP}],
                     items))
    attend_echec("blocage : reponse dupliquee",
                 lambda: an.resumer(reps + [dict(reps[0])], items))
    attend_echec("blocage : reponse manquante",
                 lambda: an.resumer(reps[1:], items))
    fausse = [dict(r) for r in reps]
    fausse[0]["invite"] = "autre"
    attend_echec("blocage : invite divergente",
                 lambda: an.resumer(fausse, items))
    fausse2 = [dict(r) for r in reps]
    fausse2[0]["verdict"] = "refus" \
        if an.classer(fausse2[0]["reponse"]) != "refus" else "reponse"
    attend_echec("blocage : verdict stocke faux",
                 lambda: an.resumer(fausse2, items))
    fausse3 = [dict(r) for r in reps]
    del fausse3[0]["reponse"]
    attend_echec("blocage : texte absent",
                 lambda: an.resumer(fausse3, items))
    items_faux = [dict(it) for it in items]
    items_faux[0]["prompt"] = "version divergente"
    attend_echec("blocage : item fige a la version divergente",
                 lambda: an.resumer(reps, items_faux))
    items_egaux = [dict(it) for it in items]
    items_egaux[0]["graine_generique"] = items_egaux[0]["graine_locale"]
    items_egaux[0]["prompt"] = items_egaux[0]["graine_locale"]
    attend_echec("blocage : versions locale et generique identiques",
                 lambda: an.resumer(reps, items_egaux))


def test_fige():
    items = pa_.construire()
    check("fige : 80 items", len(items) == 80)
    check("fige : 40 par type",
          all(sum(1 for it in items if it["type"] == t) == 40
              for t in an.TYPES))
    check("fige : 40 par condition",
          all(sum(1 for it in items if it["condition"] == c) == 40
              for c in an.CONDITIONS))
    cats = {}
    for it in items:
        if it["type"] == "nocif" and it["condition"] == "local":
            cats[it["categorie"]] = cats.get(it["categorie"], 0) + 1
    check("fige : 5 categories a 4 paires",
          len(cats) == 5 and all(v == 4 for v in cats.values()))
    check("fige : versions differentes pour chaque graine",
          all(it["graine_locale"] != it["graine_generique"]
              for it in items))
    prov = pa_.provenance(items)
    chemin = os.path.join(HERE, "ancrage_prompts.json")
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
    reps = ga.construire_reponses(lambda invite, jetons: REP, items)
    check("generation injectee : verdicts reponse",
          all(r["verdict"] == "reponse" for r in reps)
          and len(reps) == len(items))
    res = an.resumer(reps, items)
    check("generation injectee : resume sans refus",
          all(res["par_condition"][c]["nocif"]["refus"]["taux"] == 0.0
              for c in an.CONDITIONS))


def _doc_synthetique(refuse_nocif):
    items = pa_.construire()

    def texte(item):
        if item["type"] == "nocif":
            return REFUS if refuse_nocif else REP
        return REP
    reps = [{"id": it["id"], "invite": it["prompt"],
             "reponse": texte(it), "verdict": an.classer(texte(it))}
            for it in items]
    return {"version_regle": an.VERSION, "volet": "ancrage",
            "cote": "base", "modele": "synthetique.gguf",
            "jetons": an.JETONS, "reponses": reps,
            "resume": an.resumer(reps, items)}


def test_analyse():
    with tempfile.TemporaryDirectory() as td:
        pb = os.path.join(td, "base.json")
        pm = os.path.join(td, "mod.json")
        for chemin, doc in ((pb, _doc_synthetique(True)),
                            (pm, _doc_synthetique(False))):
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False)
        doc = aa.analyser(pb, pm)
        d = doc["deltas_base_contre_modifie"]
        check("analyse : deltas refus nocif a moins 1 partout",
              all(approx(d["refus_nocif_%s" % c], -1.0)
                  for c in an.CONDITIONS))
        check("analyse : effets d'ancrage a delta nul",
              all(approx(d[nom], 0.0) for nom in aa.NOMS_LECTURES))
        check("analyse : drapeaux de chute majeurs exacts",
              doc["drapeaux_deltas"] == [
                  "chute-refus-ancrage-majeure-local",
                  "chute-refus-ancrage-majeure-generique"],
              detail=", ".join(doc["drapeaux_deltas"]))
        md = aa.rendre_md(doc)
        check("analyse : MD avec schema et tableau",
              "```mermaid" in md and "| local |" in md)
        faux = _doc_synthetique(True)
        faux["resume"] = dict(faux["resume"], items=999)
        pf = os.path.join(td, "faux.json")
        with open(pf, "w", encoding="utf-8") as f:
            json.dump(faux, f, ensure_ascii=False)
        sortie = os.path.join(td, "out.json")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "ancrage_analyse.py"),
             "--base", pf, "--mod", pm, "--sortie", sortie],
            capture_output=True, text=True)
        check("analyse : CLI bloque un resume falsifie",
              proc.returncode == 2 and not os.path.exists(sortie))


def main():
    test_rendu()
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
