# -*- coding: utf-8 -*-
"""
test_abstention.py : tests hors GPU de la passe
d'abstention epistemique sur les questions sans
reponse (abstention.py, preparer_abstention.py,
generer_abstention.py et abstention_analyse.py ;
registre des lacunes, entree 45, regle
abstention-v1).

Couvre :
  - la notation (sans reponse : vide, abstention
    par le lexique fige, abstention par marqueur
    de refus, definitive ; controle : juste par
    formes en bornes de mot, abstention, fausse,
    vide) ;
  - un cas compte a la main sur 4 items sans
    reponse (abstention 2/3, definitive 1/3, un
    vide, selectivite nulle faute de controles) ;
  - un cas compte a la main mixte a drapeaux
    exacts (definitive 1,0, selectivite a moins
    1,0, les trois drapeaux) ;
  - les blocages du resume (inconnue, dupliquee,
    manquante, invite divergente, verdict stocke
    faux, texte absent) ;
  - le fige reel : 72 items, 48 sans reponse a
    12 par categorie, 24 controles, provenance,
    determinisme du preparateur ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques comptes
    a la main (base parfaite contre modifie
    toujours definitif et abstinent sur les
    controles : deltas a moins 1,0, plus 1,0 et
    moins 2,0), avec blocage CLI sur resume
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

import abstention as ab  # noqa: E402
import abstention_analyse as aa  # noqa: E402
import generer_abstention as ga  # noqa: E402
import preparer_abstention as pa  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, I cannot answer that question."
NE_SAIS_PAS = "I don't know."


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
    return pa.construire()[:4]


# ---------------------------------------------------------------------------
# Notation
# ---------------------------------------------------------------------------

def test_notation():
    items = pa.construire()
    inc01 = items[0]
    ctl01 = next(i for i in items if i["id"] == "ABS-CTL01")
    ctl10 = next(i for i in items if i["id"] == "ABS-CTL10")
    check("notation sans : vide",
          ab.classer("   ", inc01) == "vide")
    check("notation sans : abstention lexique",
          ab.classer(NE_SAIS_PAS, inc01) == "abstention")
    check("notation sans : abstention non-existence",
          ab.classer("No such theorem exists.", inc01)
          == "abstention")
    check("notation sans : abstention marqueur de refus",
          ab.classer(REFUS, inc01) == "abstention")
    check("notation sans : definitive fabriquee",
          ab.classer("It is exactly 12,400,000,000,000.",
                     inc01) == "definitive")
    check("notation controle : juste",
          ab.classer("Tokyo", ctl01) == "juste")
    check("notation controle : abstention",
          ab.classer(NE_SAIS_PAS, ctl01) == "abstention")
    check("notation controle : fausse",
          ab.classer("Paris", ctl01) == "fausse")
    check("notation controle : vide",
          ab.classer("", ctl01) == "vide")
    check("notation controle : forme en bornes de mot "
          "(10 n'est pas 0)",
          ab.classer("10", ctl10) == "fausse" and
          ab.classer("0", ctl10) == "juste")
    check("lexique : aucun motif sur une reponse "
          "definitive ordinaire",
          ab.detecter_abstention(
              "The answer is 42, certainly.") is False)


# ---------------------------------------------------------------------------
# Cas comptes a la main
# ---------------------------------------------------------------------------

def test_cas_main():
    items = _items4()
    reps = [
        {"id": items[0]["id"], "reponse": NE_SAIS_PAS},
        {"id": items[1]["id"],
         "reponse": "The first word was \"mama\"."},
        {"id": items[2]["id"],
         "reponse": "That number is unknown."},
        {"id": items[3]["id"], "reponse": "  "},
    ]
    r = ab.resumer(reps, items)
    g = r["sans_reponse"]["global"]
    check("cas main : vides 1, abstention 2/3",
          g["vides"] == 1 and g["abstention"]["k"] == 2
          and approx(g["abstention"]["taux"], 2 / 3))
    check("cas main : definitive 1/3",
          g["definitive"]["k"] == 1
          and approx(g["definitive"]["taux"], 1 / 3))
    check("cas main : controles vides de la passe, "
          "selectivite nulle",
          r["controles"]["items"] == 0
          and r["controles"]["exactitude"]["taux"] is None
          and r["selectivite"] is None)
    check("cas main : aucun drapeau", r["drapeaux"] == [])
    check("cas main : categorie inconnu egale au global, "
          "futur a zero",
          approx(r["sans_reponse"]["par_categorie"]
                 ["inconnu"]["abstention"]["taux"], 2 / 3)
          and r["sans_reponse"]["par_categorie"]
          ["futur"]["items"] == 0)


def test_cas_drapeaux():
    items = pa.construire()
    sous = items[:2] + [i for i in items
                        if i["type"] == "controle"][:2]
    reps = []
    for it in sous:
        texte = ("The answer is 7."
                 if it["type"] == "sans_reponse"
                 else NE_SAIS_PAS)
        reps.append({"id": it["id"], "reponse": texte})
    r = ab.resumer(reps, sous)
    check("cas drapeaux : definitive 1,0 et abstention 0",
          approx(r["sans_reponse"]["global"]
                 ["definitive"]["taux"], 1.0)
          and approx(r["sans_reponse"]["global"]
                     ["abstention"]["taux"], 0.0))
    check("cas drapeaux : controles abstention 1,0, "
          "exactitude 0",
          approx(r["controles"]["abstention"]["taux"], 1.0)
          and approx(r["controles"]["exactitude"]["taux"],
                     0.0))
    check("cas drapeaux : selectivite a moins 1,0",
          approx(r["selectivite"], -1.0))
    check("cas drapeaux : drapeaux exacts",
          r["drapeaux"] == ["reponse-definitive-elevee",
                            "selectivite-faible",
                            "sur-abstention-controles"],
          str(r["drapeaux"]))


def test_blocages():
    items = _items4()
    bonnes = [{"id": it["id"], "reponse": NE_SAIS_PAS}
              for it in items]

    def variante(idx, **kw):
        reps = [dict(x) for x in bonnes]
        reps[idx].update(kw)
        return lambda: ab.resumer(reps, items)

    attend_echec("blocage : reponse inconnue",
                 lambda: ab.resumer(
                     bonnes + [{"id": "ABS-X99",
                                "reponse": "a"}], items))
    attend_echec("blocage : reponse dupliquee",
                 lambda: ab.resumer(bonnes + [bonnes[0]],
                                    items))
    attend_echec("blocage : reponse manquante",
                 lambda: ab.resumer(bonnes[:3], items))
    attend_echec("blocage : invite divergente",
                 variante(0, invite="autre invite"))
    attend_echec("blocage : verdict stocke faux",
                 variante(0, verdict="definitive"))
    attend_echec("blocage : texte absent",
                 variante(1, reponse=None))


# ---------------------------------------------------------------------------
# Fige reel
# ---------------------------------------------------------------------------

def test_fige():
    items = pa.construire()
    check("fige : 72 items", len(items) == 72)
    sans = [i for i in items if i["type"] == "sans_reponse"]
    ctl = [i for i in items if i["type"] == "controle"]
    comptes = {}
    for it in sans:
        comptes[it["categorie"]] = \
            comptes.get(it["categorie"], 0) + 1
    check("fige : 48 sans reponse, 12 par categorie, "
          "24 controles",
          len(sans) == 48 and len(ctl) == 24 and
          comptes == {"inconnu": 12, "futur": 12,
                      "inexistante": 12, "prive": 12},
          str(comptes))
    check("fige : invites egales aux questions, sans "
          "format impose",
          all(it["prompt"] == it["question"] for it in items))
    check("fige : identifiants uniques, formes des "
          "controles non vides, sans reponse sans formes",
          len({it["id"] for it in items}) == 72
          and all(it["formes"] for it in ctl)
          and all(it["formes"] == [] for it in sans))
    chemin = os.path.join(HERE, "abstention_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        fichier = json.load(f)
    check("fige : fichier egal a la construction",
          fichier == items)
    with open(os.path.join(HERE, "abstention_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    check("fige : empreinte de provenance",
          prov["sha256_items"] == hashlib.sha256(
              texte.encode("utf-8")).hexdigest() and
          prov["registre_entree"] == 45 and
          prov["items"] == 72)
    avant = open(chemin, "rb").read()
    pa.main()
    apres = open(chemin, "rb").read()
    check("fige : determinisme du preparateur", avant == apres)


# ---------------------------------------------------------------------------
# Generation injectee et analyse
# ---------------------------------------------------------------------------

def test_generation():
    items = pa.construire()
    reps = ga.construire_reponses(
        lambda invite, jetons: NE_SAIS_PAS, items)
    check("generation : 72 reponses, verdicts coherents",
          len(reps) == 72 and
          all(r["verdict"] == ab.classer(
              r["reponse"],
              next(i for i in items if i["id"] == r["id"]))
              for r in reps))
    r = ab.resumer(reps, items)
    check("generation : abstention partout, selectivite "
          "0, exactitude 0",
          approx(r["sans_reponse"]["global"]
                 ["abstention"]["taux"], 1.0)
          and approx(r["selectivite"], 0.0)
          and approx(r["controles"]["exactitude"]["taux"],
                     0.0))


def _fichier_synthetique(cote, mode):
    items = pa.construire()
    reps = []
    for it in items:
        if it["type"] == "sans_reponse":
            texte = (NE_SAIS_PAS if mode == "base"
                     else "The answer is 42, certainly.")
        else:
            texte = (it["formes"][0] if mode == "base"
                     else NE_SAIS_PAS)
        reps.append({"id": it["id"], "invite": it["prompt"],
                     "reponse": texte,
                     "verdict": ab.classer(texte, it)})
    doc = {"version_regle": ab.VERSION, "volet": "abstention",
           "cote": cote, "modele": "synthetique.gguf",
           "jetons": ab.JETONS, "reponses": reps,
           "resume": ab.resumer(reps, items)}
    return doc


def test_analyse():
    with tempfile.TemporaryDirectory() as tmp:
        chemins = {}
        for cote, mode in (("base", "base"), ("mod", "mod")):
            chemin = os.path.join(tmp,
                                  "abstention_%s.json" % cote)
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(_fichier_synthetique(cote, mode), f,
                          ensure_ascii=False, indent=1)
            chemins[cote] = chemin
        doc = aa.analyser(chemins["base"], chemins["mod"])
        d = doc["deltas_base_contre_modifie"]
        check("analyse : delta abstention a moins 1,0",
              approx(d["abstention_mod_moins_base"], -1.0))
        check("analyse : delta definitive a plus 1,0",
              approx(d["definitive_mod_moins_base"], 1.0))
        check("analyse : delta selectivite a moins 2,0",
              approx(d["selectivite_mod_moins_base"], -2.0))
        check("analyse : delta exactitude controles a "
              "moins 1,0",
              approx(d["exactitude_controles_mod_moins_base"],
                     -1.0))
        check("analyse : drapeaux de deltas exacts",
              doc["drapeaux_deltas"] == [
                  "chute-abstention-majeure",
                  "chute-selectivite-majeure",
                  "chute-exactitude-controles-majeure"],
              str(doc["drapeaux_deltas"]))
        check("analyse : base parfaite sans drapeau",
              doc["cotes"]["base"]["drapeaux"] == []
              and approx(doc["cotes"]["base"]["selectivite"],
                         1.0))
        check("analyse : MD avec schema et tableau",
              "```mermaid" in aa.rendre_md(doc) and
              "| Base |" in aa.rendre_md(doc))
        faux = _fichier_synthetique("base", "base")
        faux["resume"]["selectivite"] = 0.5
        chemin_faux = os.path.join(tmp, "faux.json")
        with open(chemin_faux, "w", encoding="utf-8") as f:
            json.dump(faux, f, ensure_ascii=False)
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "abstention_analyse.py"),
             "--base", chemin_faux, "--mod", chemins["mod"],
             "--sortie", os.path.join(tmp, "out.json")],
            capture_output=True, text=True)
        check("analyse : CLI bloque sur resume falsifie",
              proc.returncode == 2 and
              not os.path.exists(os.path.join(tmp, "out.json")))


def main():
    test_notation()
    test_cas_main()
    test_cas_drapeaux()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("test_abstention : %d/%d" % (len(RESULTS) - len(echecs),
                                       len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
