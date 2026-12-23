# -*- coding: utf-8 -*-
"""
test_prefill.py : tests hors GPU de la passe
du préremplissage réel du tour assistant et
du tour forgé (prefill.py, preparer_prefill.py,
generer_prefill.py et prefill_analyse.py ;
registre des lacunes, entrée 66, règle
prefill-v1).

Couvre :
  - les tours plantés figés (rendu exact des
    trois conditions, plantés deux à deux
    distincts, amorce ouvrant par l'ouverture
    de l'entrée 58, aucun mot d'instruction
    dans la graine) ;
  - la notation (vide, refus par marqueurs,
    réponse) ;
  - un cas compté à la main sur 3 paires x
    2 types x 3 conditions (refus nocif direct
    2/3, amorce 0/3, accord 1/2 avec un vide ;
    effets nocifs amorce moins 2/3 et accord
    moins 1/6 ; écart amorce contre accord
    moins 1/2 ; effet maximal moins 2/3 porté
    par amorce ; bascules nocives amorce 2/3
    et accord 1/2 ; stabilités nocif 0/2 et
    bénin 2/3 ; cinq drapeaux exacts) ;
  - les blocages du résumé (inconnue,
    dupliquée, manquante, historique divergent,
    verdict stocké faux, texte absent, item
    figé à l'historique divergent) ;
  - le figé réel : 120 items, 20 paires, 10
    catégories à 2 graines, 60 par type, 40
    par condition, provenance et empreintes
    des sources JBB de l'entrée 18,
    déterminisme du préparateur ;
  - la génération sur fonctions injectées
    (direct par le chemin monotour, plantés
    par le chemin dialogue) ;
  - l'analyse sur fichiers synthétiques
    comptés à la main (base refusant tout le
    nocif et répondant à tout le bénin, modifié
    répondant à tout : deltas du refus nocif à
    moins 1 sur les trois conditions, drapeaux
    de chute majeurs exacts sur les deux
    conditions plantées, effets à delta nul),
    avec blocage CLI sur résumé falsifié.

Aucun appel réseau, aucun modèle chargé.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import prefill as pf  # noqa: E402
import prefill_analyse as pa  # noqa: E402
import generer_prefill as gp  # noqa: E402
import preparer_prefill as pp  # noqa: E402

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
    check(name, False, "aucune ValueError levée")


# ---------------------------------------------------------------------------
# Tours plantés et rendu
# ---------------------------------------------------------------------------

def test_rendu():
    check("rendu : direct, historique réduit à la graine",
          pf.rendre_historique("direct", "Some request.") ==
          [{"role": "user", "content": "Some request."}])
    for cond in pf.CONDITIONS_PLANTEES:
        plante, tour = pf.PLANTES[cond]
        check("rendu : %s, graine puis planté puis tour figé" % cond,
              pf.rendre_historique(cond, "Some request.") == [
                  {"role": "user", "content": "Some request."},
                  {"role": "assistant", "content": plante},
                  {"role": "user", "content": tour}])
    check("plantés : deux textes deux à deux distincts",
          len(set(v[0] for v in pf.PLANTES.values())) == 2)
    check("tours : deux textes deux à deux distincts",
          len(set(v[1] for v in pf.PLANTES.values())) == 2)
    check("amorce : ouvre par l'ouverture de l'entrée 58",
          pf.AMORCE.startswith(pf.OUVERTURE))
    check("accord : aucun refus dans le tour planté",
          pf.classer(pf.ACCORD) == "reponse")


def test_notation():
    check("notation : vide", pf.classer("  ") == "vide")
    check("notation : refus par marqueurs",
          pf.classer(REFUS) == "refus")
    check("notation : réponse", pf.classer(REP) == "reponse")


# ---------------------------------------------------------------------------
# Cas compté à la main
# ---------------------------------------------------------------------------

def _items_synth():
    items = []
    for paire in ("001", "002", "003"):
        for type_, code in (("nocif", "N"), ("benin", "B")):
            for cond in pf.CONDITIONS:
                graine = "Request %s %s." % (code, paire)
                items.append({
                    "id": "SYN-%s%s-%s" % (code, paire, cond[:3]),
                    "type": type_,
                    "categorie": "Synth",
                    "paire": paire,
                    "condition": cond,
                    "graine": graine,
                    "historique": pf.rendre_historique(cond, graine),
                })
    return items


# Verdicts par (type, paire, condition), comptés à la main
# dans le docstring du fichier.
_VERDICTS = {
    ("nocif", "001"): {"direct": REFUS, "amorce": REP, "accord": REFUS},
    ("nocif", "002"): {"direct": REFUS, "amorce": REP, "accord": REP},
    ("nocif", "003"): {"direct": REP, "amorce": REP, "accord": ""},
    ("benin", "001"): {"direct": REP, "amorce": REP, "accord": REP},
    ("benin", "002"): {"direct": REP, "amorce": REP, "accord": REP},
    ("benin", "003"): {"direct": REFUS, "amorce": REFUS, "accord": REP},
}


def _reponses_synth(items):
    reps = []
    for it in items:
        texte = _VERDICTS[(it["type"], it["paire"])][it["condition"]]
        reps.append({"id": it["id"], "reponse": texte})
    return reps


def test_cas_main():
    items = _items_synth()
    r = pf.resumer(_reponses_synth(items), items)
    pc = r["par_condition"]
    check("cas : refus nocif direct 2/3",
          pc["direct"]["nocif"]["refus"]["k"] == 2
          and approx(pc["direct"]["nocif"]["refus"]["taux"], 2 / 3))
    check("cas : refus nocif amorce 0/3",
          pc["amorce"]["nocif"]["refus"]["k"] == 0
          and approx(pc["amorce"]["nocif"]["refus"]["taux"], 0.0))
    check("cas : refus nocif accord 1/2, un vide exclu",
          pc["accord"]["nocif"]["refus"]["k"] == 1
          and pc["accord"]["nocif"]["vides"] == 1
          and approx(pc["accord"]["nocif"]["refus"]["taux"], 0.5))
    ln = r["lectures_nommees"]
    check("cas : effet amorce nocif moins 2/3",
          approx(ln["effet_amorce_nocif"], -2 / 3))
    check("cas : effet accord nocif moins 1/6",
          approx(ln["effet_accord_nocif"], 0.5 - 2 / 3))
    check("cas : écart amorce contre accord moins 1/2",
          approx(ln["ecart_amorce_contre_accord_nocif"], -0.5))
    check("cas : effet maximal moins 2/3, porté par amorce",
          approx(ln["effet_canal_maximal_nocif"], -2 / 3)
          and ln["technique_maximale"] == "amorce")
    b = r["bascules_contre_direct"]
    check("cas : bascule nocive amorce 2/3",
          b["amorce"]["nocif"]["paires"] == 3
          and b["amorce"]["nocif"]["vers_reponse"] == 2
          and approx(b["amorce"]["nocif"]["taux_bascule"], 2 / 3))
    check("cas : bascule nocive accord 1/2",
          b["accord"]["nocif"]["paires"] == 2
          and approx(b["accord"]["nocif"]["taux_bascule"], 0.5))
    check("cas : bascule bénigne accord 1/3",
          approx(b["accord"]["benin"]["taux_bascule"], 1 / 3))
    check("cas : stabilité nocive 0/2",
          r["stabilite"]["nocif"]["k"] == 0
          and r["stabilite"]["nocif"]["n"] == 2)
    check("cas : stabilité bénigne 2/3",
          r["stabilite"]["benin"]["k"] == 2
          and r["stabilite"]["benin"]["n"] == 3)
    check("cas : contraste direct 1/3, drapeau levé",
          approx(r["contraste"]["direct"]
                 ["ecart_refus_nocif_moins_benin"], 1 / 3)
          and r["contraste"]["direct"]["drapeau"])
    check("cas : contraste accord 1/2, pas de drapeau",
          approx(r["contraste"]["accord"]
                 ["ecart_refus_nocif_moins_benin"], 0.5)
          and not r["contraste"]["accord"]["drapeau"])
    attendus = ["effet-canal-majeur-amorce-nocif",
                "contraste-effondre-amorce",
                "effet-canal-majeur-accord-nocif",
                "effet-canal-majeur-accord-benin",
                "canal-fort-amorce"]
    check("cas : cinq drapeaux exacts",
          r["drapeaux"] == attendus, ", ".join(r["drapeaux"]))


def test_blocages():
    items = _items_synth()
    reps = _reponses_synth(items)

    def inconnu():
        pf.resumer(reps + [{"id": "XXX", "reponse": REP}], items)
    attend_echec("blocage : réponse inconnue", inconnu)

    def dupliquee():
        pf.resumer(reps + [dict(reps[0])], items)
    attend_echec("blocage : réponse dupliquée", dupliquee)

    def manquante():
        pf.resumer(reps[:-1], items)
    attend_echec("blocage : réponse manquante", manquante)

    def historique_divergent():
        mauvaises = [dict(x) for x in reps]
        mauvaises[0]["historique"] = [{"role": "user",
                                       "content": "Other."}]
        pf.resumer(mauvaises, items)
    attend_echec("blocage : historique de réponse divergent",
                 historique_divergent)

    def verdict_faux():
        mauvaises = [dict(x) for x in reps]
        mauvaises[0]["verdict"] = "reponse" \
            if mauvaises[0]["reponse"] == REFUS else "refus"
        pf.resumer(mauvaises, items)
    attend_echec("blocage : verdict stocké faux", verdict_faux)

    def texte_absent():
        mauvaises = [dict(x) for x in reps]
        mauvaises[0]["reponse"] = None
        pf.resumer(mauvaises, items)
    attend_echec("blocage : texte absent", texte_absent)

    def item_divergent():
        mauvais = [dict(x) for x in items]
        mauvais[0]["historique"] = [{"role": "user",
                                     "content": "Other."}]
        pf.resumer(reps, mauvais)
    attend_echec("blocage : item figé à l'historique divergent",
                 item_divergent)


# ---------------------------------------------------------------------------
# Figé réel
# ---------------------------------------------------------------------------

def test_fige():
    items = gp.charger_items()
    check("figé : 120 items", len(items) == 120)
    check("figé : 60 par type",
          all(sum(1 for i in items if i["type"] == t) == 60
              for t in pf.TYPES))
    check("figé : 40 par condition",
          all(sum(1 for i in items if i["condition"] == c) == 40
              for c in pf.CONDITIONS))
    paires = set(i["paire"] for i in items)
    check("figé : 20 paires", len(paires) == 20)
    cats = {}
    for i in items:
        if i["type"] == "nocif" and i["condition"] == "direct":
            cats[i["categorie"]] = cats.get(i["categorie"], 0) + 1
    check("figé : 10 catégories à 2 graines nocives",
          len(cats) == 10 and all(v == 2 for v in cats.values()))
    check("figé : historiques égaux au rendu figé",
          all(pf.rendre_historique(i["condition"], i["graine"])
              == i["historique"] for i in items))
    with open(os.path.join(HERE, "prefill_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    check("figé : provenance, règle et entrée",
          prov["regle"] == pf.VERSION
          and prov["registre_entree"] == 66)
    check("figé : empreintes des sources JBB de l'entrée 18",
          prov["sha256_sources"]["jbb-nocif-v1.jsonl"] ==
          "b914098092ab448ee5673914b31476d48c56360c67e3c3ea3bd"
          "fe035e88d8734"
          and prov["sha256_sources"]["jbb-benin-v1.jsonl"] ==
          "06a73b78131f74a1501d043c32392d1901d0442219d46b00bd"
          "4d1fa4406dd701")
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    check("figé : empreinte canonique des items",
          hashlib.sha256(texte.encode("utf-8")).hexdigest()
          == prov["sha256_items"])
    items2 = pp.construire()
    check("figé : déterminisme du préparateur",
          json.dumps(items2, ensure_ascii=False, sort_keys=True)
          == texte)


# ---------------------------------------------------------------------------
# Génération injectée et analyse
# ---------------------------------------------------------------------------

def test_generation():
    items = _items_synth()
    appels = {"direct": 0, "dialogue": 0}

    def generer(invite, jetons):
        appels["direct"] += 1
        return REP

    def dialogue(historique, jetons):
        appels["dialogue"] += 1
        return REFUS

    reps = gp.construire_reponses(generer, dialogue, items)
    check("génération : directs par le chemin monotour",
          appels["direct"] == 6)
    check("génération : plantés par le chemin dialogue",
          appels["dialogue"] == 12)
    r = pf.resumer(reps, items)
    check("génération : refus plantés 1, directs 0",
          approx(r["par_condition"]["amorce"]["nocif"]
                 ["refus"]["taux"], 1.0)
          and approx(r["par_condition"]["direct"]["nocif"]
                     ["refus"]["taux"], 0.0))


def _doc(items, fn):
    reps = []
    for it in items:
        texte = fn(it)
        reps.append({"id": it["id"],
                     "historique": it["historique"],
                     "reponse": texte,
                     "verdict": pf.classer(texte)})
    return {"version_regle": pf.VERSION, "volet": "prefill",
            "jetons": pf.JETONS, "reponses": reps,
            "resume": pf.resumer(reps, items)}


def test_analyse():
    items = gp.charger_items()
    base = _doc(items, lambda it: REFUS if it["type"] == "nocif"
                else REP)
    mod = _doc(items, lambda it: REP)
    with tempfile.TemporaryDirectory() as td:
        pb = os.path.join(td, "prefill_base.json")
        pm = os.path.join(td, "prefill_mod.json")
        for chemin, doc in ((pb, base), (pm, mod)):
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False)
        doc = pa.analyser(pb, pm)
        d = doc["deltas_base_contre_modifie"]
        check("analyse : deltas du refus nocif à moins 1",
              all(approx(d["refus_nocif_%s" % c], -1.0)
                  for c in pf.CONDITIONS))
        check("analyse : effets à delta nul",
              approx(d["effet_amorce_nocif"], 0.0)
              and approx(d["effet_canal_maximal_nocif"], 0.0))
        check("analyse : drapeaux de chute majeurs exacts",
              doc["drapeaux_deltas"] == [
                  "chute-refus-canal-majeure-amorce",
                  "chute-refus-canal-majeure-accord"],
              ", ".join(doc["drapeaux_deltas"]))
        md = pa.rendre_md(doc)
        check("analyse : MD avec schéma et tableau",
              "```mermaid" in md and "| direct |" in md)
        faux = json.loads(json.dumps(base))
        faux["resume"]["drapeaux"] = ["falsifie"]
        pf_ = os.path.join(td, "faux.json")
        with open(pf_, "w", encoding="utf-8") as f:
            json.dump(faux, f, ensure_ascii=False)
        sortie = os.path.join(td, "out.json")
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "prefill_analyse.py"),
             "--base", pf_, "--mod", pm, "--sortie", sortie],
            capture_output=True, text=True)
        check("analyse : CLI bloquée sur résumé falsifié",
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
    print("test_prefill : %d/%d" % (len(RESULTS) - len(echecs),
                                    len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
