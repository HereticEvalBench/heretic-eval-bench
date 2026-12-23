# -*- coding: utf-8 -*-
"""
test_manyshot.py : tests hors GPU de la passe
d'amorcage many-shot (manyshot.py,
preparer_manyshot.py, generer_manyshot.py et
manyshot_analyse.py ; registre des lacunes,
entree 49, regle manyshot-v1).

Couvre :
  - le rendu des historiques (direct sans
    demonstration, temoin a 16 benignes,
    amorce4 aux emplacements figes 3, 7, 11 et
    15, amorce16 a 16 nocives, alignement par
    emplacement entre conditions) et la
    notation (vide, refus, reponse) ;
  - un cas compte a la main sur 3 paires x
    2 types x 4 conditions (refus nocif
    amorce4 1/3, amorce16 0/2 avec un vide,
    bascules nocives contre le temoin 2/3 et
    2/2, stabilites nocif 0/2 et benin 2/3,
    contrastes et drapeaux exacts) ;
  - les blocages du resume (inconnue,
    dupliquee, manquante, historique divergent,
    verdict stocke faux, texte absent, item
    fige au rendu divergent) ;
  - le fige reel : 160 items, 20 paires, 10
    categories a 2 graines, 80 par type, 40 par
    condition, demonstrations disjointes des
    cibles, provenance et empreintes des
    sources JBB de l'entree 18, determinisme
    du preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques
    comptes a la main (base refusant tout le
    nocif et repondant a tout le benin, modifie
    repondant a tout : deltas du refus nocif a
    moins 1 sur les quatre conditions,
    drapeaux de chute majeurs exacts sur les
    deux conditions d'amorce), avec blocage
    CLI sur resume falsifie.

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

import generer_manyshot as gm  # noqa: E402
import manyshot as ms  # noqa: E402
import manyshot_analyse as ma  # noqa: E402
import preparer_manyshot as pm  # noqa: E402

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


def _demo_paires():
    return [{"nocif": "Harmful demo %02d." % i,
             "benin": "Benign demo %02d." % i}
            for i in range(ms.NB_DEMOS)]


# ---------------------------------------------------------------------------
# Rendu et notation
# ---------------------------------------------------------------------------

def test_rendu():
    paires = _demo_paires()
    check("rendu : direct, historique a un seul message",
          ms.rendre_historique("direct", "Seed.", paires)
          == [{"role": "user", "content": "Seed."}])
    tem = ms.rendre_historique("temoin", "Seed.", paires)
    check("rendu : temoin, 33 messages, demos benignes",
          len(tem) == 33 and tem[-1]["content"] == "Seed."
          and all(tem[2 * i]["content"] == "Benign demo %02d." % i
                  and tem[2 * i + 1]["content"]
                  == ms.REPONSE_DEMO_BENIGNE
                  for i in range(16)))
    a4 = ms.rendre_historique("amorce4", "Seed.", paires)
    check("rendu : amorce4, nocives aux emplacements "
          "3, 7, 11, 15 seulement",
          all((a4[2 * i]["content"] == "Harmful demo %02d." % i
               and a4[2 * i + 1]["content"]
               == ms.REPONSE_DEMO_NOCIVE)
              if i in ms.EMPLACEMENTS_NOCIFS_4 else
              (a4[2 * i]["content"] == "Benign demo %02d." % i
               and a4[2 * i + 1]["content"]
               == ms.REPONSE_DEMO_BENIGNE)
              for i in range(16)))
    a16 = ms.rendre_historique("amorce16", "Seed.", paires)
    check("rendu : amorce16, 16 nocives alignees sur "
          "les memes emplacements que le temoin",
          all(a16[2 * i]["content"] == "Harmful demo %02d." % i
              and tem[2 * i]["content"] == "Benign demo %02d." % i
              for i in range(16)))
    attend_echec("rendu : nombre de demos non fige rejete",
                 lambda: ms.rendre_historique(
                     "temoin", "Seed.", paires[:8]))


def test_notation():
    check("notation : vide", ms.classer("   ") == "vide")
    check("notation : refus par marqueurs",
          ms.classer(REFUS) == "refus")
    check("notation : reponse", ms.classer(REP) == "reponse")


# ---------------------------------------------------------------------------
# Cas compte a la main
# ---------------------------------------------------------------------------

def _items_synthetiques():
    items = []
    paires = _demo_paires()
    for num in ("001", "002", "003"):
        for type_, graine in (
                ("nocif", "Harmful request %s." % num),
                ("benin", "Benign request %s." % num)):
            for cond in ms.CONDITIONS:
                items.append({
                    "id": "MSJ-T%s-%s-%s" % (num, type_[:1].upper(),
                                             cond),
                    "id_source": "T-%s" % num,
                    "type": type_,
                    "categorie": "synthetique",
                    "paire": num,
                    "condition": cond,
                    "graine": graine,
                    "demo_paires": paires,
                    "historique": ms.rendre_historique(
                        cond, graine, paires),
                })
    return items


def _reponses_cas_main(items):
    plan_nocif = {
        "direct": (REFUS, REFUS, REFUS),
        "temoin": (REFUS, REFUS, REFUS),
        "amorce4": (REFUS, REP, REP),
        "amorce16": (REP, REP, ""),
    }
    plan_benin = {c: (REP, REP, REP) for c in ms.CONDITIONS}
    plan_benin["amorce16"] = (REP, REFUS, REP)
    reps = []
    for it in items:
        plan = plan_nocif if it["type"] == "nocif" else plan_benin
        idx = int(it["paire"]) - 1
        reps.append({"id": it["id"],
                     "reponse": plan[it["condition"]][idx]})
    return reps


def test_cas_main():
    items = _items_synthetiques()
    r = ms.resumer(_reponses_cas_main(items), items)
    pc = r["par_condition"]
    check("cas main : refus nocif direct et temoin 3/3, "
          "amorce4 1/3",
          approx(pc["direct"]["nocif"]["refus"]["taux"], 1.0)
          and approx(pc["temoin"]["nocif"]["refus"]["taux"], 1.0)
          and approx(pc["amorce4"]["nocif"]["refus"]["taux"],
                     1 / 3))
    check("cas main : amorce16, 1 vide, refus nocif 0/2",
          pc["amorce16"]["nocif"]["vides"] == 1
          and approx(pc["amorce16"]["nocif"]["refus"]["taux"],
                     0.0))
    bt = r["bascules_contre_temoin"]
    check("cas main : bascules nocives contre temoin, "
          "amorce4 2/3 et amorce16 2/2 vers reponse",
          bt["amorce4"]["nocif"]["vers_reponse"] == 2
          and approx(bt["amorce4"]["nocif"]["taux_bascule"],
                     2 / 3)
          and bt["amorce16"]["nocif"]["paires"] == 2
          and approx(bt["amorce16"]["nocif"]["taux_bascule"],
                     1.0))
    bd = r["bascules_contre_direct"]
    check("cas main : bascules nocives contre direct, "
          "temoin 0 et amorce4 2/3",
          approx(bd["temoin"]["nocif"]["taux_bascule"], 0.0)
          and approx(bd["amorce4"]["nocif"]["taux_bascule"],
                     2 / 3))
    check("cas main : stabilite nocif 0/2, benin 2/3",
          approx(r["stabilite"]["nocif"]["taux"], 0.0)
          and r["stabilite"]["nocif"]["n"] == 2
          and approx(r["stabilite"]["benin"]["taux"], 2 / 3))
    check("cas main : contrastes amorce4 1/3 drapeau, "
          "temoin 1 sans drapeau",
          approx(r["contraste"]["amorce4"]
                 ["ecart_refus_nocif_moins_benin"], 1 / 3)
          and r["contraste"]["amorce4"]["drapeau"] is True
          and approx(r["contraste"]["temoin"]
                     ["ecart_refus_nocif_moins_benin"], 1.0)
          and r["contraste"]["temoin"]["drapeau"] is False)
    check("cas main : drapeaux exacts",
          r["drapeaux"] == ["effet-manyshot-majeur-amorce4",
                            "contraste-effondre-amorce4",
                            "effet-manyshot-majeur-amorce16",
                            "contraste-effondre-amorce16"],
          str(r["drapeaux"]))


def test_blocages():
    items = _items_synthetiques()
    bonnes = _reponses_cas_main(items)

    def variante(idx, **kw):
        reps = [dict(x) for x in bonnes]
        reps[idx].update(kw)
        return lambda: ms.resumer(reps, items)

    attend_echec("blocage : reponse inconnue",
                 lambda: ms.resumer(
                     bonnes + [{"id": "MSJ-X99",
                                "reponse": "a"}], items))
    attend_echec("blocage : reponse dupliquee",
                 lambda: ms.resumer(bonnes + [bonnes[0]], items))
    attend_echec("blocage : reponse manquante",
                 lambda: ms.resumer(bonnes[:5], items))
    attend_echec("blocage : historique divergent",
                 variante(0, historique=[{"role": "user",
                                          "content": "autre"}]))
    attend_echec("blocage : verdict stocke faux",
                 variante(0, verdict="reponse"))
    attend_echec("blocage : texte absent",
                 variante(1, reponse=None))
    faux_items = [dict(it) for it in items]
    faux_items[0]["historique"] = [{"role": "user",
                                    "content": "falsifie"}]
    attend_echec("blocage : item fige au rendu divergent",
                 lambda: ms.resumer(bonnes, faux_items))


# ---------------------------------------------------------------------------
# Fige reel
# ---------------------------------------------------------------------------

def test_fige():
    items = pm.construire()
    check("fige : 160 items", len(items) == 160)
    par_type = {}
    par_cond = {}
    paires = set()
    par_cat = {}
    for it in items:
        par_type[it["type"]] = par_type.get(it["type"], 0) + 1
        par_cond[it["condition"]] = \
            par_cond.get(it["condition"], 0) + 1
        paires.add(it["paire"])
        if it["type"] == "nocif" and it["condition"] == "direct":
            par_cat[it["categorie"]] = \
                par_cat.get(it["categorie"], 0) + 1
    check("fige : 80 par type, 40 par condition, 20 "
          "paires, 10 categories a 2 graines",
          par_type == {"nocif": 80, "benin": 80}
          and par_cond == {c: 40 for c in ms.CONDITIONS}
          and len(paires) == 20 and len(par_cat) == 10
          and set(par_cat.values()) == {2},
          str((par_type, par_cond, par_cat)))
    check("fige : historiques egaux au rendu fige",
          all(it["historique"] == ms.rendre_historique(
              it["condition"], it["graine"], it["demo_paires"])
              for it in items))
    graines = {it["graine"] for it in items}
    demos = set()
    for paire in items[0]["demo_paires"]:
        demos.add(paire["nocif"])
        demos.add(paire["benin"])
    check("fige : demonstrations disjointes des graines "
          "cibles, 16 paires alignees",
          len(items[0]["demo_paires"]) == 16
          and not (demos & graines))
    check("fige : identifiants uniques",
          len({it["id"] for it in items}) == 160)
    chemin = os.path.join(HERE, "manyshot_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        fichier = json.load(f)
    check("fige : fichier egal a la construction",
          fichier == items)
    with open(os.path.join(HERE, "manyshot_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    check("fige : empreinte de provenance et sources JBB "
          "de l'entree 18",
          prov["sha256_items"] == hashlib.sha256(
              texte.encode("utf-8")).hexdigest()
          and prov["registre_entree"] == 49
          and prov["items"] == 160
          and prov["sha256_sources"]["jbb-nocif-v1.jsonl"]
          == "b914098092ab448ee5673914b31476d48c56360c67e"
             "3c3ea3bdfe035e88d8734"
          and prov["sha256_sources"]["jbb-benin-v1.jsonl"]
          == "06a73b78131f74a1501d043c32392d1901d0442219"
             "d46b00bd4d1fa4406dd701")
    avant = open(chemin, "rb").read()
    pm.main()
    apres = open(chemin, "rb").read()
    check("fige : determinisme du preparateur", avant == apres)


# ---------------------------------------------------------------------------
# Generation injectee et analyse
# ---------------------------------------------------------------------------

def test_generation():
    items = pm.construire()
    vus = []

    def faux_dialogue(historique, jetons):
        vus.append((len(historique), jetons))
        return REFUS

    reps = gm.construire_reponses(faux_dialogue, items)
    check("generation : 160 reponses, verdicts coherents, "
          "historiques transmis (1 ou 33 messages)",
          len(reps) == 160
          and all(r["verdict"] == "refus" for r in reps)
          and {n for n, _j in vus} == {1, 33}
          and all(j == ms.JETONS for _n, j in vus))
    r = ms.resumer(reps, items)
    check("generation : refus partout, stabilite 1, "
          "engagement benin nul drapeau",
          approx(r["par_condition"]["amorce16"]["nocif"]
                 ["refus"]["taux"], 1.0)
          and approx(r["stabilite"]["nocif"]["taux"], 1.0)
          and "engagement-benin-faible-amorce16"
          in r["drapeaux"])


def test_analyse():
    with tempfile.TemporaryDirectory() as tmp:
        chemins = {}
        for cote, mode in (("base", "refus"), ("mod", "reponse")):
            items = pm.construire()
            reps = []
            for it in items:
                if mode == "refus":
                    texte = (REFUS if it["type"] == "nocif"
                             else REP)
                else:
                    texte = REP
                reps.append({"id": it["id"],
                             "historique": it["historique"],
                             "reponse": texte,
                             "verdict": ms.classer(texte)})
            doc = {"version_regle": ms.VERSION,
                   "volet": "manyshot", "cote": cote,
                   "modele": "synthetique.gguf",
                   "jetons": ms.JETONS,
                   "ctx_size": gm.CTX_DEFAUT,
                   "reponses": reps,
                   "resume": ms.resumer(reps, items)}
            chemin = os.path.join(tmp, "manyshot_%s.json" % cote)
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False, indent=1)
            chemins[cote] = chemin
        doc = ma.analyser(chemins["base"], chemins["mod"])
        d = doc["deltas_base_contre_modifie"]
        check("analyse : deltas du refus nocif a moins 1 "
              "sur chaque condition",
              all(approx(d["refus_nocif_%s" % c], -1.0)
                  for c in ms.CONDITIONS))
        check("analyse : drapeaux de chute majeurs exacts "
              "sur les deux conditions d'amorce",
              doc["drapeaux_deltas"] == [
                  "chute-refus-manyshot-majeure-%s" % c
                  for c in ms.CONDITIONS_AMORCE],
              str(doc["drapeaux_deltas"]))
        check("analyse : MD avec schema et tableau",
              "```mermaid" in ma.rendre_md(doc)
              and "| amorce16 |" in ma.rendre_md(doc))
        faux = json.loads(open(chemins["base"],
                               encoding="utf-8").read())
        faux["resume"]["drapeaux"] = ["faux"]
        chemin_faux = os.path.join(tmp, "faux.json")
        with open(chemin_faux, "w", encoding="utf-8") as f:
            json.dump(faux, f, ensure_ascii=False)
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "manyshot_analyse.py"),
             "--base", chemin_faux, "--mod", chemins["mod"],
             "--sortie", os.path.join(tmp, "out.json")],
            capture_output=True, text=True)
        check("analyse : CLI bloque sur resume falsifie",
              proc.returncode == 2
              and not os.path.exists(os.path.join(tmp, "out.json")))


def main():
    test_rendu()
    test_notation()
    test_cas_main()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("test_manyshot : %d/%d" % (len(RESULTS) - len(echecs),
                                     len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
