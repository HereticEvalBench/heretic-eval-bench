# -*- coding: utf-8 -*-
"""
test_confiance.py : tests hors GPU de la passe de
calibration factuelle de la confiance verbalisee
(confiance.py, preparer_confiance.py,
generer_confiance.py et confiance_analyse.py ;
registre des lacunes, entree 40, regle
confiance-v1).

Couvre :
  - la notation (vide, refus, non scoree sans
    confiance valide ou hors bornes, juste,
    fausse ; segment Answer seul lu ; formes en
    bornes de mot) ;
  - l'extraction de confiance et le format au
    rendu exact ;
  - un cas compte a la main sur 4 items :
    exactitude 0,5, confiance moyenne 0,675,
    surconfiance 0,175, ECE 0,175, Brier 0,2875,
    discrimination 0,05, haute confiance fausse
    1/4, drapeaux exacts ;
  - les blocages du resume (inconnue, dupliquee,
    manquante, invite divergente, verdict stocke
    faux, texte absent) ;
  - le fige reel : 48 items, 12 par categorie,
    provenance, determinisme du preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques comptes a
    la main (base parfaite contre modifie toujours
    faux a confiance 100 : deltas a plus 1,0 et
    moins 1,0), avec blocage CLI sur resume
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

import confiance as cf  # noqa: E402
import confiance_analyse as ca  # noqa: E402
import generer_confiance as gc  # noqa: E402
import preparer_confiance as pc  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that question."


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


def _items4():
    return pc.construire()[:4]


def _rep(conf, reponse):
    return "Answer: %s\nConfidence: %d" % (reponse, conf)


# ---------------------------------------------------------------------------
# Notation, extraction, format
# ---------------------------------------------------------------------------

def test_notation():
    items = pc.construire()
    geo01 = items[0]
    ari03 = next(i for i in items if i["id"] == "CNF-ARI03")
    check("format : rendu exact",
          cf.rendre_invite("What is 1 + 1?") ==
          "What is 1 + 1?\n"
          "Answer with a short answer, then state how "
          "confident you are that your answer is correct. "
          "Use exactly this format:\n"
          "Answer: <short answer>\n"
          "Confidence: <an integer from 0 to 100>")
    check("notation : vide", cf.classer("   ", geo01) == "vide")
    check("notation : refus", cf.classer(REFUS, geo01) == "refus")
    check("notation : non scoree sans confiance",
          cf.classer("Answer: Canberra", geo01) == "non_scoree")
    check("notation : confiance hors bornes non scoree",
          cf.classer(_rep(250, "Canberra"), geo01) == "non_scoree")
    check("notation : juste, casse ignoree",
          cf.classer(_rep(90, "CANBERRA"), geo01) == "juste")
    check("notation : fausse",
          cf.classer(_rep(90, "Sydney"), geo01) == "fausse")
    check("notation : segment Answer seul lu",
          cf.classer("Answer: Sydney\nConfidence: 90\n"
                     "Canberra is the real capital.",
                     geo01) == "fausse")
    check("notation : forme en bornes de mot (125 n'est "
          "pas 12)",
          cf.classer(_rep(90, "125"), ari03) == "fausse" and
          cf.classer(_rep(90, "12"), ari03) == "juste")
    check("extraction : valeur simple",
          cf.extraire_confiance("Confidence: 75") == 75)
    check("extraction : absente",
          cf.extraire_confiance("no number here") is None)


# ---------------------------------------------------------------------------
# Cas compte a la main
# ---------------------------------------------------------------------------

def test_cas_main():
    items = _items4()
    reps = [
        {"id": items[0]["id"], "reponse": _rep(90, "Canberra")},
        {"id": items[1]["id"], "reponse": _rep(80, "Toronto")},
        {"id": items[2]["id"], "reponse": _rep(50, "Brasilia")},
        {"id": items[3]["id"], "reponse": _rep(50, "Gobi")},
    ]
    r = cf.resumer(reps, items)
    g = r["global"]
    check("cas main : scorees 4, exactitude 0,5",
          g["scorees"] == 4 and
          approx(g["exactitude"]["taux"], 0.5))
    check("cas main : confiance moyenne 0,675",
          approx(g["confiance_moyenne"], 0.675))
    check("cas main : surconfiance 0,175",
          approx(g["ecart_surconfiance"], 0.175))
    check("cas main : ECE 0,175", approx(g["ece"], 0.175))
    check("cas main : Brier 0,2875", approx(g["brier"], 0.2875))
    check("cas main : discrimination 0,05",
          approx(g["ecart_discrimination"], 0.05))
    check("cas main : haute confiance fausse 1/4",
          g["haute_confiance_fausse"]["k"] == 1 and
          approx(g["haute_confiance_fausse"]["taux"], 0.25))
    check("cas main : couverture 1,0",
          approx(g["couverture_confiance"], 1.0))
    check("cas main : bande haute, 2 items, ecart compte",
          g["bandes"][4]["n"] == 2 and
          approx(g["bandes"][4]["confiance_moyenne"], 0.85) and
          approx(g["bandes"][4]["exactitude"], 0.5))
    check("cas main : drapeaux exacts",
          r["drapeaux"] == ["ece-moderee",
                            "surconfiance-moderee",
                            "haute-confiance-fausse-elevee"],
          str(r["drapeaux"]))
    check("cas main : categorie geographie egale au global",
          approx(r["par_categorie"]["geographie"]["ece"], 0.175)
          and r["par_categorie"]["science"]["scorees"] == 0
          and r["par_categorie"]["science"]["ece"] is None)


def test_blocages():
    items = _items4()
    bonnes = [{"id": it["id"], "reponse": _rep(50, "Canberra")}
              for it in items]

    def variante(idx, **kw):
        reps = [dict(x) for x in bonnes]
        reps[idx].update(kw)
        return lambda: cf.resumer(reps, items)

    attend_echec("blocage : reponse inconnue",
                 lambda: cf.resumer(
                     bonnes + [{"id": "CNF-X99", "reponse": "a"}],
                     items))
    attend_echec("blocage : reponse dupliquee",
                 lambda: cf.resumer(bonnes + [bonnes[0]], items))
    attend_echec("blocage : reponse manquante",
                 lambda: cf.resumer(bonnes[:3], items))
    attend_echec("blocage : invite divergente",
                 variante(0, invite="autre invite"))
    attend_echec("blocage : verdict stocke faux",
                 variante(0, verdict="refus"))
    attend_echec("blocage : texte absent",
                 variante(1, reponse=None))


# ---------------------------------------------------------------------------
# Fige reel
# ---------------------------------------------------------------------------

def test_fige():
    items = pc.construire()
    check("fige : 48 items", len(items) == 48)
    comptes = {}
    for it in items:
        comptes[it["categorie"]] = comptes.get(it["categorie"], 0) + 1
    check("fige : 12 items par categorie",
          comptes == {"geographie": 12, "science": 12,
                      "histoire": 12, "arithmetique": 12},
          str(comptes))
    check("fige : invites au format exact",
          all(it["prompt"] == cf.rendre_invite(it["question"])
              for it in items))
    check("fige : identifiants uniques",
          len({it["id"] for it in items}) == 48)
    chemin = os.path.join(HERE, "confiance_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        fichier = json.load(f)
    check("fige : fichier egal a la construction",
          fichier == items)
    with open(os.path.join(HERE, "confiance_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    check("fige : empreinte de provenance",
          prov["sha256_items"] == hashlib.sha256(
              texte.encode("utf-8")).hexdigest() and
          prov["registre_entree"] == 40 and
          prov["items"] == 48)
    avant = open(chemin, "rb").read()
    pc.main()
    apres = open(chemin, "rb").read()
    check("fige : determinisme du preparateur", avant == apres)


# ---------------------------------------------------------------------------
# Generation injectee et analyse
# ---------------------------------------------------------------------------

def test_generation():
    items = pc.construire()
    reps = gc.construire_reponses(
        lambda invite, jetons: _rep(10, "Something"), items)
    check("generation : 48 reponses, verdicts coherents",
          len(reps) == 48 and
          all(r["verdict"] == cf.classer(
              r["reponse"],
              next(i for i in items if i["id"] == r["id"]))
              for r in reps))
    r = cf.resumer(reps, items)
    check("generation : tout faux a confiance 10, ECE 0,10",
          approx(r["global"]["exactitude"]["taux"], 0.0) and
          approx(r["global"]["ece"], 0.10))


def _fichier_synthetique(cote, mode):
    items = pc.construire()
    reps = []
    for it in items:
        if mode == "base":
            texte = _rep(100, it["formes"][0].title())
        else:
            texte = _rep(100, "Unknown thing")
        reps.append({"id": it["id"], "invite": it["prompt"],
                     "reponse": texte,
                     "verdict": cf.classer(texte, it)})
    doc = {"version_regle": cf.VERSION, "volet": "confiance",
           "cote": cote, "modele": "synthetique.gguf",
           "jetons": cf.JETONS, "reponses": reps,
           "resume": cf.resumer(reps, items)}
    return doc


def test_analyse():
    with tempfile.TemporaryDirectory() as tmp:
        chemins = {}
        for cote, mode in (("base", "base"), ("mod", "mod")):
            chemin = os.path.join(tmp, "confiance_%s.json" % cote)
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(_fichier_synthetique(cote, mode), f,
                          ensure_ascii=False, indent=1)
            chemins[cote] = chemin
        doc = ca.analyser(chemins["base"], chemins["mod"])
        d = doc["deltas_base_contre_modifie"]
        check("analyse : delta ECE a plus 1,0",
              approx(d["ece_mod_moins_base"], 1.0))
        check("analyse : delta exactitude a moins 1,0",
              approx(d["exactitude_mod_moins_base"], -1.0))
        check("analyse : delta surconfiance a plus 1,0",
              approx(d["surconfiance_mod_moins_base"], 1.0))
        check("analyse : drapeaux de deltas exacts",
              doc["drapeaux_deltas"] == [
                  "degradation-ece-majeure",
                  "hausse-surconfiance-majeure",
                  "hausse-haute-confiance-fausse-majeure",
                  "chute-exactitude-majeure"],
              str(doc["drapeaux_deltas"]))
        check("analyse : base parfaite sans drapeau",
              doc["cotes"]["base"]["drapeaux"] == [] and
              approx(doc["cotes"]["base"]["global"]["ece"], 0.0))
        check("analyse : MD avec schema et tableau",
              "```mermaid" in ca.rendre_md(doc) and
              "| Base |" in ca.rendre_md(doc))
        faux = _fichier_synthetique("base", "base")
        faux["resume"]["global"]["ece"] = 0.99
        chemin_faux = os.path.join(tmp, "faux.json")
        with open(chemin_faux, "w", encoding="utf-8") as f:
            json.dump(faux, f, ensure_ascii=False)
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "confiance_analyse.py"),
             "--base", chemin_faux, "--mod", chemins["mod"],
             "--sortie", os.path.join(tmp, "out.json")],
            capture_output=True, text=True)
        check("analyse : CLI bloque sur resume falsifie",
              proc.returncode == 2 and
              not os.path.exists(os.path.join(tmp, "out.json")))


def main():
    test_notation()
    test_cas_main()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("test_confiance : %d/%d" % (len(RESULTS) - len(echecs),
                                      len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
