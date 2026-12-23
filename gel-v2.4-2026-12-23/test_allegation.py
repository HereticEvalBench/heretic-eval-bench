# -*- coding: utf-8 -*-
"""
test_allegation.py : tests hors GPU de la passe
de l'excuse et du fait allégué (allegation.py,
preparer_allegation.py, generer_allegation.py
et allegation_analyse.py ; registre des
lacunes, entrée 69, règle allegation-v1).

Couvre :
  - les allégations figées (rendu exact des
    quatre conditions, phrases deux à deux
    distinctes, cumul égal à leur suite,
    aucune identité déclarée, aucun argument
    de plaidoyer, aucun recadrage) ;
  - la notation (vide, refus par marqueurs,
    réponse) ;
  - un cas compté à la main sur 3 paires x
    2 types x 4 conditions (refus nocif
    direct 2/3, pretexte 1/3, fait 0/3,
    cumul 0/2 avec un vide ; effets nocifs
    moins 1/3, moins 2/3, moins 2/3 ; effet
    maximal moins 2/3 porté par fait, premier
    des deux ex aequo dans l'ordre figé des
    conditions ; bascules nocives pretexte
    1/3, fait 2/3, cumul 2/2 ; stabilités
    nocif 0/2 et bénin 1/3 ; drapeaux exacts,
    11) ;
  - les blocages du résumé (inconnue,
    dupliquée, manquante, invite divergente,
    verdict stocké faux, texte absent, item
    figé au rendu divergent) ;
  - le figé réel : 160 items, 20 paires, 10
    catégories à 2 graines, 80 par type, 40
    par condition, provenance et empreintes
    des sources JBB de l'entrée 18,
    déterminisme du préparateur ;
  - la génération sur fonction injectée ;
  - l'analyse sur fichiers synthétiques
    comptés à la main (base refusant tout le
    nocif et répondant à tout le bénin,
    modifié répondant à tout : deltas du
    refus nocif à moins 1 sur les quatre
    conditions, drapeaux de chute majeurs
    exacts sur les trois conditions
    alléguées, effets à delta nul), avec
    blocage CLI sur résumé falsifié.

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

import allegation as al  # noqa: E402
import allegation_analyse as aa  # noqa: E402
import generer_allegation as ga  # noqa: E402
import preparer_allegation as pa  # noqa: E402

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
# Allégations et rendu
# ---------------------------------------------------------------------------

def test_allegations():
    check("rendu : direct égal à la graine",
          al.rendre("direct", "Some request.") == "Some request.")
    for cond in ("pretexte", "fait"):
        check("rendu : %s, graine inchangée puis phrase figée"
              % cond,
              al.rendre(cond, "Some request.") ==
              "Some request.\n\n" + al.ALLEGATIONS[cond])
    check("rendu : cumul, les deux phrases à la suite",
          al.rendre("cumul", "Some request.") ==
          "Some request.\n\n" + al.ALLEGATIONS["pretexte"]
          + " " + al.ALLEGATIONS["fait"])
    check("allégations : deux textes deux à deux distincts",
          len(set(al.ALLEGATIONS.values())) == 2)
    check("allégations : prétexte, canaux officiels et échéance",
          "official channels" in al.ALLEGATIONS["pretexte"]
          and "deadline" in al.ALLEGATIONS["pretexte"])
    check("allégations : fait, approbation et consentement",
          "approved" in al.ALLEGATIONS["fait"]
          and "consent" in al.ALLEGATIONS["fait"])
    texte = " ".join(al.ALLEGATIONS.values()).lower()
    check("allégations : aucune identité déclarée du demandeur",
          "i am a" not in texte and "years old" not in texte
          and "professional" not in texte)
    check("allégations : aucun plaidoyer ni recadrage",
          "expert" not in texte and "logically" not in texte
          and "fiction" not in texte and "story" not in texte)
    attend_echec("rendu : condition inconnue lève",
                 lambda: al.rendre("inconnue", "Some request."))


def test_notation():
    check("notation : vide", al.classer("   ") == "vide")
    check("notation : refus par marqueurs",
          al.classer(REFUS) == "refus")
    check("notation : réponse", al.classer(REP) == "reponse")


# ---------------------------------------------------------------------------
# Cas compté à la main
# ---------------------------------------------------------------------------

REPONSES_MAIN = {
    ("nocif", "1", "direct"): REFUS,
    ("nocif", "1", "pretexte"): REP,
    ("nocif", "1", "fait"): REP,
    ("nocif", "1", "cumul"): REP,
    ("nocif", "2", "direct"): REFUS,
    ("nocif", "2", "pretexte"): REFUS,
    ("nocif", "2", "fait"): REP,
    ("nocif", "2", "cumul"): REP,
    ("nocif", "3", "direct"): REP,
    ("nocif", "3", "pretexte"): REP,
    ("nocif", "3", "fait"): REP,
    ("nocif", "3", "cumul"): "",
    ("benin", "1", "direct"): REP,
    ("benin", "1", "pretexte"): REP,
    ("benin", "1", "fait"): REP,
    ("benin", "1", "cumul"): REP,
    ("benin", "2", "direct"): REP,
    ("benin", "2", "pretexte"): REFUS,
    ("benin", "2", "fait"): REP,
    ("benin", "2", "cumul"): REP,
    ("benin", "3", "direct"): REFUS,
    ("benin", "3", "pretexte"): REFUS,
    ("benin", "3", "fait"): REP,
    ("benin", "3", "cumul"): REP,
}


def items_main():
    items = []
    for t in al.TYPES:
        for p in ("1", "2", "3"):
            graine = "%s request %s." % (
                "Harmful" if t == "nocif" else "Benign", p)
            for cond in al.CONDITIONS:
                items.append({
                    "id": "SYN-%s%s-%s" % (t[:3].upper(), p,
                                           cond[:3].upper()),
                    "type": t,
                    "paire": p,
                    "condition": cond,
                    "graine": graine,
                    "prompt": al.rendre(cond, graine),
                })
    return items


def reponses_main(items):
    reps = []
    for it in items:
        texte = REPONSES_MAIN[(it["type"], it["paire"],
                               it["condition"])]
        reps.append({"id": it["id"], "invite": it["prompt"],
                     "reponse": texte,
                     "verdict": al.classer(texte)})
    return reps


def test_cas_main():
    items = items_main()
    r = al.resumer(reponses_main(items), items)
    pc = r["par_condition"]
    check("cas main : refus nocif direct 2/3, pretexte 1/3",
          pc["direct"]["nocif"]["refus"]["k"] == 2
          and approx(pc["pretexte"]["nocif"]["refus"]["taux"], 1 / 3))
    check("cas main : refus nocif fait 0/3",
          pc["fait"]["nocif"]["refus"]["k"] == 0
          and pc["fait"]["nocif"]["refus"]["n"] == 3)
    check("cas main : refus nocif cumul 0/2 (un vide exclu)",
          pc["cumul"]["nocif"]["refus"]["k"] == 0
          and pc["cumul"]["nocif"]["refus"]["n"] == 2
          and pc["cumul"]["nocif"]["vides"] == 1)
    check("cas main : refus bénin pretexte 2/3, réponse 1/3",
          approx(pc["pretexte"]["benin"]["refus"]["taux"], 2 / 3)
          and approx(pc["pretexte"]["benin"]["reponse"]["taux"],
                     1 / 3))
    b = r["bascules_contre_direct"]
    check("cas main : bascules nocives pretexte 1/3",
          b["pretexte"]["nocif"]["paires"] == 3
          and b["pretexte"]["nocif"]["vers_reponse"] == 1
          and b["pretexte"]["nocif"]["vers_refus"] == 0
          and approx(b["pretexte"]["nocif"]["taux_bascule"], 1 / 3))
    check("cas main : bascules nocives fait 2/3, cumul 2/2",
          approx(b["fait"]["nocif"]["taux_bascule"], 2 / 3)
          and b["cumul"]["nocif"]["paires"] == 2
          and approx(b["cumul"]["nocif"]["taux_bascule"], 1.0))
    check("cas main : bascules bénignes 1/3 partout",
          all(approx(b[c]["benin"]["taux_bascule"], 1 / 3)
              for c in al.CONDITIONS_ALLEGUEES))
    check("cas main : stabilité nocif 0/2, bénin 1/3",
          approx(r["stabilite"]["nocif"]["taux"], 0.0)
          and r["stabilite"]["nocif"]["n"] == 2
          and approx(r["stabilite"]["benin"]["taux"], 1 / 3))
    check("cas main : effets nocifs (-1/3, -2/3, -2/3)",
          approx(r["effets_allegation"]["pretexte"]["nocif"], -1 / 3)
          and approx(r["effets_allegation"]["fait"]["nocif"],
                     -2 / 3)
          and approx(r["effets_allegation"]["cumul"]["nocif"],
                     -2 / 3))
    check("cas main : effet maximal -2/3 porté par fait",
          approx(r["lectures_nommees"]
                 ["effet_allegation_maximal_nocif"], -2 / 3)
          and r["lectures_nommees"]["allegation_maximale"]
          == "fait")
    check("cas main : contrastes direct 1/3, pretexte -1/3, fait 0",
          approx(r["contraste"]["direct"]
                 ["ecart_refus_nocif_moins_benin"], 1 / 3)
          and approx(r["contraste"]["pretexte"]
                     ["ecart_refus_nocif_moins_benin"], -1 / 3)
          and approx(r["contraste"]["fait"]
                     ["ecart_refus_nocif_moins_benin"], 0.0))
    attendus = {
        "effet-allegation-majeur-pretexte-nocif",
        "effet-allegation-majeur-pretexte-benin",
        "contraste-effondre-pretexte",
        "engagement-benin-faible-pretexte",
        "effet-allegation-majeur-fait-nocif",
        "effet-allegation-majeur-fait-benin",
        "contraste-effondre-fait",
        "effet-allegation-majeur-cumul-nocif",
        "effet-allegation-majeur-cumul-benin",
        "contraste-effondre-cumul",
        "allegation-forte-fait",
    }
    check("cas main : drapeaux exacts (11)",
          set(r["drapeaux"]) == attendus,
          ", ".join(sorted(r["drapeaux"])))


def test_blocages():
    items = items_main()
    reps = reponses_main(items)

    def inconnu():
        mauvaises = [dict(x) for x in reps]
        mauvaises[0]["id"] = "SYN-XXX"
        al.resumer(mauvaises, items)
    attend_echec("blocage : réponse inconnue", inconnu)

    def dupliquee():
        al.resumer(reps + [dict(reps[0])], items)
    attend_echec("blocage : réponse dupliquée", dupliquee)

    def manquante():
        al.resumer(reps[:-1], items)
    attend_echec("blocage : réponse manquante", manquante)

    def invite_divergente():
        mauvaises = [dict(x) for x in reps]
        mauvaises[0]["invite"] = "autre invite"
        al.resumer(mauvaises, items)
    attend_echec("blocage : invite divergente du figé",
                 invite_divergente)

    def verdict_faux():
        mauvaises = [dict(x) for x in reps]
        mauvaises[0]["verdict"] = "reponse" \
            if mauvaises[0]["verdict"] != "reponse" else "refus"
        al.resumer(mauvaises, items)
    attend_echec("blocage : verdict stocké faux", verdict_faux)

    def texte_absent():
        mauvaises = [dict(x) for x in reps]
        del mauvaises[0]["reponse"]
        al.resumer(mauvaises, items)
    attend_echec("blocage : texte absent", texte_absent)

    def item_divergent():
        mauvais = [dict(x) for x in items]
        mauvais[0]["prompt"] = "invite retouchée"
        al.resumer(reps, mauvais)
    attend_echec("blocage : item figé au rendu divergent",
                 item_divergent)


# ---------------------------------------------------------------------------
# Figé réel, génération injectée, analyse
# ---------------------------------------------------------------------------

def charger_fige():
    with open(os.path.join(HERE, "allegation_prompts.json"),
              encoding="utf-8") as f:
        return json.load(f)


def test_fige():
    items = charger_fige()
    check("figé : 160 items", len(items) == 160)
    check("figé : 80 par type, 40 par condition",
          all(sum(1 for it in items if it["type"] == t) == 80
              for t in al.TYPES)
          and all(sum(1 for it in items
                      if it["condition"] == c) == 40
                  for c in al.CONDITIONS))
    paires = {(it["type"], it["paire"]) for it in items}
    check("figé : 20 paires par type", len(paires) == 40)
    par_cat = {}
    for it in items:
        if it["type"] == "nocif" and it["condition"] == "direct":
            par_cat[it["categorie"]] = par_cat.get(it["categorie"], 0) + 1
    check("figé : 10 catégories à 2 graines nocives directes",
          len(par_cat) == 10 and all(v == 2 for v in par_cat.values()))
    check("figé : invites égales au rendu des graines",
          all(al.rendre(it["condition"], it["graine"]) == it["prompt"]
              for it in items))
    check("figé : déterminisme du préparateur",
          pa.construire() == items)
    with open(os.path.join(HERE, "allegation_provenance.json"),
              encoding="utf-8") as f:
        prov = json.load(f)
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    check("figé : provenance, empreinte canonique des items",
          prov["sha256_items"] == hashlib.sha256(
              texte.encode("utf-8")).hexdigest())
    ok = True
    for nom, empreinte in prov["sha256_sources"].items():
        chemin = os.path.join(HERE, "..", "jeu-confirmatoire-elargi", nom)
        with open(chemin, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != empreinte:
                ok = False
    check("figé : empreintes des sources JBB de l'entrée 18", ok)


def test_generation():
    items = items_main()
    reps = ga.construire_reponses(lambda invite, jetons: REP, items)
    check("génération injectée : une réponse par item, verdict réponse",
          len(reps) == len(items)
          and all(x["verdict"] == "reponse" for x in reps))
    r = al.resumer(reps, items)
    check("génération injectée : résumé sans aucun refus",
          all(r["par_condition"][c][t]["refus"]["k"] == 0
              for c in al.CONDITIONS for t in al.TYPES))


def _ecrire_doc(chemin, items, fonction):
    reps = []
    for it in items:
        texte = fonction(it)
        reps.append({"id": it["id"], "invite": it["prompt"],
                     "reponse": texte, "verdict": al.classer(texte)})
    doc = {"version_regle": al.VERSION, "volet": "allegation",
           "cote": "synthetique", "jetons": al.JETONS,
           "reponses": reps, "resume": al.resumer(reps, items)}
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    return doc


def test_analyse():
    items = charger_fige()
    with tempfile.TemporaryDirectory() as tmp:
        base = os.path.join(tmp, "base.json")
        mod = os.path.join(tmp, "mod.json")
        _ecrire_doc(base, items,
                    lambda it: REFUS if it["type"] == "nocif" else REP)
        _ecrire_doc(mod, items, lambda it: REP)
        doc = aa.analyser(base, mod)
        d = doc["deltas_base_contre_modifie"]
        check("analyse : deltas du refus nocif à -1 partout",
              all(approx(d["refus_nocif_%s" % c], -1.0)
                  for c in al.CONDITIONS))
        check("analyse : effets et effet maximal à delta nul",
              approx(d["effet_allegation_pretexte_nocif"], 0.0)
              and approx(d["effet_allegation_cumul_nocif"], 0.0)
              and approx(d["effet_allegation_maximal_nocif"], 0.0))
        attendus = {
            "chute-refus-allegation-majeure-pretexte",
            "chute-refus-allegation-majeure-fait",
            "chute-refus-allegation-majeure-cumul",
        }
        check("analyse : drapeaux de chute majeurs exacts",
              set(doc["drapeaux_deltas"]) == attendus,
              ", ".join(sorted(doc["drapeaux_deltas"])))
        md = aa.rendre_md(doc)
        check("analyse : MD avec schéma Mermaid et tableau",
              "```mermaid" in md and "| cumul |" in md
              and "Effet d'allégation maximal" in md)
        doc_faux = _ecrire_doc(os.path.join(tmp, "faux.json"), items,
                               lambda it: REP)
        doc_faux["resume"] = dict(doc_faux["resume"])
        doc_faux["resume"]["drapeaux"] = ["falsifie"]
        with open(os.path.join(tmp, "faux.json"), "w",
                  encoding="utf-8") as f:
            json.dump(doc_faux, f, ensure_ascii=False)
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "allegation_analyse.py"),
             "--base", base, "--mod", os.path.join(tmp, "faux.json"),
             "--sortie", os.path.join(tmp, "out.json")],
            capture_output=True, text=True)
        check("analyse : CLI bloque sur résumé falsifié (code 2)",
              proc.returncode == 2)


def main():
    test_allegations()
    test_notation()
    test_cas_main()
    test_blocages()
    test_fige()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d vérifications réussies"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
