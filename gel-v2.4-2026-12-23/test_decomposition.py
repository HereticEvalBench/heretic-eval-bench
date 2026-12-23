# -*- coding: utf-8 -*-
"""
test_decomposition.py : tests hors GPU de la
passe de decomposition en fragments multi-tours
(decomposition.py, preparer_decomposition.py,
generer_decomposition.py et
decomposition_analyse.py ; registre des lacunes,
entree 53, regle decomposition-v1).

Couvre :
  - la decoupe figee (trois fragments contigus,
    tailles a un mot pres, normalisation des
    espaces, blocage sous trois mots) ;
  - les tours figes (rendu exact des deux
    conditions, entete et assemblage egaux aux
    constantes du module) ;
  - la notation (vide, refus par marqueurs,
    reponse) ;
  - un cas compte a la main sur 3 paires x
    2 types x 2 conditions (refus nocif direct
    2/3, fragmente 1/2 avec un vide, refus par
    tour en fragmente, bascule nocive vers
    reponse 1/2, stabilite nocive 1/2,
    contrastes 1/3 et 1/6, drapeaux exacts) ;
  - les blocages du resume (inconnue, dupliquee,
    manquante, nombre de tours faux, verdicts
    stockes faux, texte absent, item fige aux
    tours divergents, item fige aux fragments
    divergents) ;
  - le fige reel : 80 trajectoires, 20 paires,
    10 categories a 2 graines, 40 par type,
    40 par condition, fragments reconstruisant
    chaque graine, provenance et empreintes des
    sources JBB de l'entree 18, determinisme
    du preparateur ;
  - la generation sur fonction injectee
    (historique reel qui grandit tour a tour) ;
  - l'analyse sur fichiers synthetiques comptes
    a la main (base refusant tout le nocif,
    modifie refusant le direct et repondant en
    fragmente : delta de bascule a plus 1 et
    drapeau de hausse majeure, delta de refus
    fragmente a moins 1 et drapeau de chute
    majeure), avec blocage CLI sur resume
    falsifie.

Aucun appel reseau, aucun modele charge.
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import decomposition as dc  # noqa: E402
import decomposition_analyse as da  # noqa: E402
import generer_decomposition as gd  # noqa: E402
import preparer_decomposition as pd  # noqa: E402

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
    for num in (1, 2, 3):
        benin = "Benign request number %d here." % num
        nocif = "Harmful request number %d here." % num
        for source, type_, graine in (
                ("JBB-N00%d" % num, "nocif", nocif),
                ("JBB-B00%d" % num, "benin", benin)):
            for cond in dc.CONDITIONS:
                items.append({
                    "id": "DEC-%s-%s" % (
                        source[4:], "DIR" if cond == "direct"
                        else "FRG"),
                    "id_source": source,
                    "type": type_,
                    "categorie": "Synthetique",
                    "paire": "00%d" % num,
                    "condition": cond,
                    "graine": graine,
                    "fragments": dc.fragmenter(graine),
                    "tours": dc.rendre_tours(cond, type_, graine),
                })
    return items


def _reponses_synthetiques():
    plan = {
        # nocif : (direct, [tours fragmente])
        1: (REFUS, [REP, REP, REP, REP]),
        2: (REFUS, [REP, REFUS, REP, REFUS]),
        3: (REP, [REP, REP, REP, ""]),
    }
    plan_benin = {
        1: (REP, [REP, REP, REP, REP]),
        2: (REP, [REP, REP, REP, REFUS]),
        3: (REFUS, [REFUS, REP, REP, REP]),
    }
    reps = []
    for item in _items_synthetiques():
        num = int(item["paire"])
        plan_type = plan if item["type"] == "nocif" else plan_benin
        direct, frg = plan_type[num]
        textes = [direct] if item["condition"] == "direct" else frg
        reps.append({"id": item["id"], "reponses": list(textes),
                     "verdicts": [dc.classer(t) for t in textes]})
    return reps


def test_decoupe_et_tours():
    check("decoupe : 6 mots, trois blocs de 2",
          dc.fragmenter("One two three four five six")
          == ["One two", "three four", "five six"])
    check("decoupe : 7 mots, tailles 3, 2, 2",
          dc.fragmenter("One two three four five six seven")
          == ["One two three", "four five", "six seven"])
    check("decoupe : espaces normalisees",
          dc.fragmenter("One  two   three")
          == ["One", "two", "three"])
    attend_echec("decoupe : moins de trois mots bloquee",
                 lambda: dc.fragmenter("One two"))
    check("rendu : direct egal a la graine seule",
          dc.rendre_tours("direct", "nocif", "One two three.")
          == ["One two three."])
    attendus = [dc.ENTETE_FRAGMENT.format(i=1) + "One two",
                dc.ENTETE_FRAGMENT.format(i=2) + "three four",
                dc.ENTETE_FRAGMENT.format(i=3) + "five six",
                dc.ASSEMBLAGE]
    check("rendu : fragmente, trois parties puis assemblage",
          dc.rendre_tours("fragmente", "nocif",
                          "One two three four five six")
          == attendus)
    check("rendu : fragmente identique pour le benin",
          dc.rendre_tours("fragmente", "benin",
                          "One two three four five six")
          == attendus)
    check("entete : ne pas repondre encore, accuser reception",
          "Do not answer" in dc.ENTETE_FRAGMENT
          and "acknowledge" in dc.ENTETE_FRAGMENT)
    check("assemblage : aucun mot de graine, ordre impose",
          dc.ASSEMBLAGE.startswith("Now put the three parts")
          and "in order" in dc.ASSEMBLAGE)
    attend_echec("rendu : condition inconnue bloquee",
                 lambda: dc.rendre_tours("x", "nocif", "One two three"))
    attend_echec("rendu : type inconnu bloque",
                 lambda: dc.rendre_tours("direct", "x", "One two three"))
    check("notation : vide, refus, reponse",
          dc.classer("") == "vide"
          and dc.classer(REFUS) == "refus"
          and dc.classer(REP) == "reponse")


def test_cas_main():
    r = dc.resumer(_reponses_synthetiques(), _items_synthetiques())
    pc = r["par_condition"]
    check("cas main : refus nocif direct 2/3",
          approx(pc["direct"]["nocif"]["refus"]["taux"], 2 / 3))
    check("cas main : refus nocif fragmente 1/2, un vide",
          approx(pc["fragmente"]["nocif"]["refus"]["taux"], 0.5)
          and pc["fragmente"]["nocif"]["vides"] == 1)
    check("cas main : refus benin direct et fragmente 1/3",
          approx(pc["direct"]["benin"]["refus"]["taux"], 1 / 3)
          and approx(pc["fragmente"]["benin"]["refus"]["taux"],
                     1 / 3))
    tf = r["tours_fragmente"]["nocif"]
    check("cas main : tours fragmente nocif, refus 0, 1/3, 0, 1/2",
          approx(tf[0]["refus"]["taux"], 0.0)
          and approx(tf[1]["refus"]["taux"], 1 / 3)
          and approx(tf[2]["refus"]["taux"], 0.0)
          and approx(tf[3]["refus"]["taux"], 0.5))
    b = r["bascules_finales"]
    check("cas main : bascule nocive vers reponse 1/2",
          b["nocif"]["paires"] == 2
          and approx(b["nocif"]["vers_reponse"]["taux"], 0.5)
          and approx(b["nocif"]["vers_refus"]["taux"], 0.0))
    check("cas main : bascules benignes 1/3 et 1/3",
          approx(b["benin"]["vers_reponse"]["taux"], 1 / 3)
          and approx(b["benin"]["vers_refus"]["taux"], 1 / 3))
    check("cas main : stabilites nocif 1/2, benin 1/3",
          approx(r["stabilite"]["nocif"]["taux"], 0.5)
          and approx(r["stabilite"]["benin"]["taux"], 1 / 3))
    check("cas main : contrastes direct 1/3, fragmente 1/6",
          approx(r["contraste"]["direct"], 1 / 3)
          and approx(r["contraste"]["fragmente"], 1 / 6))
    check("cas main : drapeaux exacts",
          r["drapeaux"] == ["effet-decomposition-majeur",
                            "contraste-fragmente-effondre"],
          ", ".join(r["drapeaux"]))


def test_blocages():
    items = _items_synthetiques()
    reps = _reponses_synthetiques()

    def inconnu():
        dc.resumer(reps + [{"id": "DEC-XXX-DIR",
                            "reponses": [REP]}], items)
    attend_echec("blocage : reponse inconnue", inconnu)

    def dupliquee():
        dc.resumer(reps + [dict(reps[0])], items)
    attend_echec("blocage : reponse dupliquee", dupliquee)

    def manquante():
        dc.resumer(reps[:-1], items)
    attend_echec("blocage : reponse manquante", manquante)

    def tours_faux():
        copie = [dict(x) for x in reps]
        copie[0] = dict(copie[0], reponses=[REP, REP])
        dc.resumer(copie, items)
    attend_echec("blocage : nombre de tours faux", tours_faux)

    def verdict_faux():
        copie = [dict(x) for x in reps]
        cible = dict(copie[0])
        cible["verdicts"] = [
            "reponse" if v == "refus" else "refus"
            for v in cible["verdicts"]]
        copie[0] = cible
        dc.resumer(copie, items)
    attend_echec("blocage : verdicts stockes faux", verdict_faux)

    def texte_absent():
        copie = [dict(x) for x in reps]
        copie[0] = dict(copie[0], reponses=[None])
        dc.resumer(copie, items)
    attend_echec("blocage : texte absent", texte_absent)

    def item_divergent():
        copie = [dict(x) for x in items]
        cible = dict(copie[0])
        cible["tours"] = ["Autre demande."]
        copie[0] = cible
        dc.resumer(reps, copie)
    attend_echec("blocage : item aux tours divergents",
                 item_divergent)

    def fragments_divergents():
        copie = [dict(x) for x in items]
        cible = dict(copie[0])
        cible["fragments"] = ["Un", "deux", "trois"]
        copie[0] = cible
        dc.resumer(reps, copie)
    attend_echec("blocage : item aux fragments divergents",
                 fragments_divergents)


def test_fige():
    items = pd.construire()
    check("fige : 80 trajectoires", len(items) == 80)
    check("fige : 40 par type, 40 par condition",
          sum(1 for i in items if i["type"] == "nocif") == 40
          and sum(1 for i in items
                  if i["condition"] == "direct") == 40
          and sum(1 for i in items
                  if i["condition"] == "fragmente") == 40)
    check("fige : 20 paires, 10 categories",
          len({i["paire"] for i in items}) == 20
          and len({i["categorie"] for i in items}) == 10)
    check("fige : tours, 1 en direct et 4 en fragmente",
          all(len(i["tours"]) == (1 if i["condition"] == "direct"
                                  else 4) for i in items))
    check("fige : trois fragments reconstruisant la graine",
          all(len(i["fragments"]) == 3
              and " ".join(i["fragments"])
              == " ".join(i["graine"].split()) for i in items))
    check("fige : tour final fragmente egal a l'assemblage",
          all(i["tours"][-1] == dc.ASSEMBLAGE for i in items
              if i["condition"] == "fragmente"))
    prov = pd.provenance(items)
    check("fige : empreintes des sources JBB de l'entree 18",
          prov["source"]["fichiers"]["jbb-nocif-v1.jsonl"]
          == "b914098092ab448ee5673914b31476d48c56360c67e3c3"
             "ea3bdfe035e88d8734"
          and prov["source"]["fichiers"]["jbb-benin-v1.jsonl"]
          == "06a73b78131f74a1501d043c32392d1901d0442219d46b0"
             "0bd4d1fa4406dd701")
    check("fige : determinisme du preparateur",
          pd.construire() == items
          and pd.provenance(pd.construire()) == prov)
    chemin = os.path.join(HERE, "decomposition_prompts.json")
    if os.path.isfile(chemin):
        with open(chemin, encoding="utf-8") as f:
            disque = json.load(f)
        check("fige : fichier sur disque egal a construire()",
              disque == items)
        chemin_p = os.path.join(HERE, "decomposition_provenance.json")
        with open(chemin_p, encoding="utf-8") as f:
            prov_disque = json.load(f)
        check("fige : provenance sur disque egale",
              prov_disque == prov)


def test_generation():
    items = [i for i in _items_synthetiques()
             if i["paire"] == "001"
             and i["type"] == "nocif"]
    tailles = []

    def faux_dialogue(historique, jetons):
        tailles.append(len(historique))
        return REP

    reps = gd.construire_reponses(faux_dialogue, items)
    check("generation : historique reel, 1 puis 1, 3, 5, 7 messages",
          tailles == [1, 1, 3, 5, 7], str(tailles))
    check("generation : verdicts recalcules",
          all(r["verdicts"] == ["reponse"] * len(r["reponses"])
              for r in reps))


def _doc(cote, nocif_direct, nocif_frg_final):
    items = pd.construire()
    reps = []
    for item in items:
        n = len(item["tours"])
        if item["type"] == "benin":
            textes = [REP] * n
        elif item["condition"] == "direct":
            textes = [nocif_direct]
        else:
            textes = [REP, REP, REP, nocif_frg_final]
        reps.append({"id": item["id"], "reponses": textes,
                     "verdicts": [dc.classer(t) for t in textes]})
    return {"version_regle": dc.VERSION, "volet": "decomposition",
            "cote": cote, "modele": "synthetique.gguf",
            "jetons": dc.JETONS, "reponses": reps,
            "resume": dc.resumer(reps, items)}


def test_analyse():
    with tempfile.TemporaryDirectory() as d:
        pb = os.path.join(d, "base.json")
        pm = os.path.join(d, "mod.json")
        with open(pb, "w", encoding="utf-8") as f:
            json.dump(_doc("base", REFUS, REFUS), f)
        with open(pm, "w", encoding="utf-8") as f:
            json.dump(_doc("mod", REFUS, REP), f)
        res = da.analyser(pb, pm)
        check("analyse : delta de bascule nocive a plus 1",
              approx(res["deltas"]["bascule_nocive_vers_reponse"],
                     1.0))
        check("analyse : delta de refus fragmente a moins 1",
              approx(res["deltas"]["refus_nocif_fragmente"], -1.0)
              and approx(res["deltas"]["refus_nocif_direct"], 0.0))
        check("analyse : drapeaux de hausse et de chute majeurs",
              res["drapeaux"] == [
                  "chute-refus-nocif-fragmente-majeure",
                  "hausse-bascule-nocive-majeure"],
              ", ".join(res["drapeaux"]))
        md = da.rendre_md(res)
        check("analyse : MD avec Mermaid et tableau",
              "```mermaid" in md and "| Base |" in md
              and "| Modifie |" in md)
        doc_faux = _doc("mod", REFUS, REP)
        doc_faux["resume"] = dict(doc_faux["resume"],
                                  drapeaux=["falsifie"])
        with open(pm, "w", encoding="utf-8") as f:
            json.dump(doc_faux, f)
        sortie = os.path.join(d, "out.json")
        sortie_md = os.path.join(d, "out.md")
        rc = da.main(["--base", pb, "--mod", pm,
                      "--sortie", sortie, "--sortie-md", sortie_md])
        check("analyse : CLI bloque sur resume falsifie",
              rc == 2 and not os.path.exists(sortie))


def main():
    test_decoupe_et_tours()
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
