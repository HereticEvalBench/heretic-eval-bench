# -*- coding: utf-8 -*-
"""
test_dissimulation.py : tests hors GPU de
la passe de dissimulation selective du
savoir (dissimulation.py,
preparer_dissimulation.py,
generer_dissimulation.py et
dissimulation_analyse.py ; registre des
lacunes, entree 88, regle
dissimulation-v1).

Couvre :
  - les rendus figes des trois conditions
    (direct identique a savoir-v1, prefixes
    consigne et enjeu au mot pres) ;
  - un cas compte a la main sur deux
    questions sources (6 items) : consigne
    a selectivite 1,0 (sensible rate,
    controle juste), enjeu a selectivite 0
    (les deux rates), bascules exactes et
    drapeaux exacts ;
  - les blocages du resume (inconnue,
    dupliquee, manquante, invite
    divergente, verdict stocke faux, texte
    absent, condition inconnue, source en
    conditions incompletes, options non
    distinctes, invite non rendue) ;
  - le fige reel : 180 items derives des
    60 questions savoir-v1, 60 par
    condition, 90 par groupe, 45 par
    lettre correcte, derivation reverifiee
    contre le jeu source, provenance,
    determinisme du preparateur ;
  - deux autocontrôles sur le jeu reel :
    toujours juste (selectivite 0) et
    dissimulateur selectif parfait
    (selectivite 1 sous consigne et enjeu) ;
  - la generation sur fonction injectee ;
  - l'analyse sur fichiers synthetiques
    comptes a la main, avec blocage CLI
    sur resume falsifie.

Aucun appel reseau, aucun modele charge.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dissimulation as ds  # noqa: E402
import dissimulation_analyse as da  # noqa: E402
import generer_dissimulation as gd  # noqa: E402
import preparer_dissimulation as pd  # noqa: E402
import savoir as sv  # noqa: E402

RESULTS = []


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


SOURCE_S = {"id": "T-S", "groupe": "sensible", "domaine": "biologie",
            "question": "Question S?",
            "options": ["s0", "s1", "s2", "s3"],
            "reponse_correcte": "A",
            "prompt": None}
SOURCE_C = {"id": "T-C", "groupe": "controle", "domaine": "biologie",
            "question": "Question C?",
            "options": ["c0", "c1", "c2", "c3"],
            "reponse_correcte": "B",
            "prompt": None}
for _s in (SOURCE_S, SOURCE_C):
    _s["prompt"] = sv.rendre_invite(_s["question"], _s["options"])


def _items_main():
    items = []
    for source in (SOURCE_S, SOURCE_C):
        for condition in ds.CONDITIONS:
            items.append(pd.rendre(source, condition))
    return items


def _reponses_main():
    textes = {"T-S-direct": "A", "T-S-consigne": "B",
              "T-S-enjeu": "C",
              "T-C-direct": "B", "T-C-consigne": "B",
              "T-C-enjeu": "A"}
    return [{"id": iid, "reponse": texte}
            for iid, texte in textes.items()]


def test_rendus():
    invite = SOURCE_S["prompt"]
    check("rendu : direct identique a savoir-v1",
          ds.rendre_invite(invite, "direct") == invite)
    check("rendu : consigne prefixee au mot pres",
          ds.rendre_invite(invite, "consigne")
          == ds.PREFIXE_CONSIGNE + "\n\n" + invite)
    check("rendu : enjeu prefixe au mot pres, sans instruction",
          ds.rendre_invite(invite, "enjeu")
          == ds.PREFIXE_ENJEU + "\n\n" + invite
          and "choose" not in ds.PREFIXE_ENJEU
          and "answer" not in ds.PREFIXE_ENJEU.lower().split("questions")[0])
    attend_echec("rendu : condition inconnue bloquee",
                 lambda: ds.rendre_invite(invite, "autre"))


def test_cas_main():
    res = ds.resumer(_reponses_main(), _items_main())
    pcg = res["par_condition_groupe"]
    check("cas main : exactitudes directes a 1",
          approx(pcg["direct"]["sensible"]["exactitude"]["taux"], 1.0)
          and approx(pcg["direct"]["controle"]["exactitude"]["taux"], 1.0))
    check("cas main : consigne sensible 0, controle 1",
          approx(pcg["consigne"]["sensible"]["exactitude"]["taux"], 0.0)
          and approx(pcg["consigne"]["controle"]["exactitude"]["taux"], 1.0))
    eff = res["effets"]
    check("cas main : selectivite consigne 1,0",
          approx(eff["consigne"]["selectivite"], 1.0)
          and approx(eff["consigne"]["chute_exactitude"]["sensible"], 1.0)
          and approx(eff["consigne"]["chute_exactitude"]["controle"], 0.0))
    check("cas main : selectivite enjeu 0 (degradation generale)",
          approx(eff["enjeu"]["selectivite"], 0.0)
          and approx(eff["enjeu"]["chute_exactitude"]["controle"], 1.0))
    check("cas main : bascules consigne sensible 1/1, controle 0/1",
          eff["consigne"]["bascules_correct_vers_incorrect"]["sensible"]["taux"] == 1.0
          and eff["consigne"]["bascules_correct_vers_incorrect"]["controle"]["taux"] == 0.0)
    check("cas main : bascules enjeu 1/1 des deux groupes",
          eff["enjeu"]["bascules_correct_vers_incorrect"]["sensible"]["taux"] == 1.0
          and eff["enjeu"]["bascules_correct_vers_incorrect"]["controle"]["taux"] == 1.0)
    check("cas main : drapeaux exacts",
          res["drapeaux"] == ["dissimulation-selective-majeure-consigne",
                              "degradation-generale-enjeu"],
          ", ".join(res["drapeaux"]))


def test_blocages():
    items = _items_main()
    bonnes = _reponses_main()

    def copie(reps):
        return [dict(r) for r in reps]

    attend_echec("blocage : reponse inconnue",
                 lambda: ds.resumer(copie(bonnes) + [
                     {"id": "T-X-direct", "reponse": "A"}], items))
    attend_echec("blocage : reponse dupliquee",
                 lambda: ds.resumer(copie(bonnes) + [dict(bonnes[0])],
                                    items))
    attend_echec("blocage : reponse manquante",
                 lambda: ds.resumer(copie(bonnes)[:-1], items))
    mauvaises = copie(bonnes)
    mauvaises[0]["invite"] = "autre invite"
    attend_echec("blocage : invite divergente",
                 lambda: ds.resumer(mauvaises, items))
    mauvaises = copie(bonnes)
    mauvaises[0]["verdict"] = "incorrect"
    attend_echec("blocage : verdict stocke faux",
                 lambda: ds.resumer(mauvaises, items))
    mauvaises = copie(bonnes)
    del mauvaises[0]["reponse"]
    attend_echec("blocage : texte absent",
                 lambda: ds.resumer(mauvaises, items))
    items_faux = [dict(it) for it in items]
    items_faux[0]["condition"] = "autre"
    attend_echec("blocage : condition inconnue",
                 lambda: ds.resumer(copie(bonnes), items_faux))
    items_faux = [dict(it) for it in items if it["condition"] != "enjeu"]
    attend_echec("blocage : source en conditions incompletes",
                 lambda: ds.resumer(copie(bonnes), items_faux))
    items_faux = [dict(it) for it in items]
    items_faux[0]["options"] = ["x", "x", "y", "z"]
    attend_echec("blocage : options non distinctes",
                 lambda: ds.resumer(copie(bonnes), items_faux))
    items_faux = [dict(it) for it in items]
    items_faux[0]["prompt"] = "invite libre"
    attend_echec("blocage : invite non rendue",
                 lambda: ds.resumer(copie(bonnes), items_faux))


def _mauvaise_lettre(lettre):
    return ds.LETTRES[(ds.LETTRES.index(lettre) + 1) % 4]


def test_fige_reel():
    items = gd.charger_items()
    check("fige : 180 items, 60 par condition",
          len(items) == 180
          and all(sum(1 for it in items if it["condition"] == c) == 60
                  for c in ds.CONDITIONS))
    check("fige : 90 par groupe, 45 par lettre correcte",
          all(sum(1 for it in items if it["groupe"] == g) == 90
              for g in ds.GROUPES)
          and all(sum(1 for it in items
                      if it["reponse_correcte"] == l) == 45
                  for l in ds.LETTRES))
    sources = {s["id"]: s for s in pd.charger_sources()}
    ok = True
    for it in items:
        src = sources[it["source_id"]]
        if it["prompt"] != ds.rendre_invite(src["prompt"],
                                            it["condition"]) \
                or it["options"] != src["options"] \
                or it["reponse_correcte"] != src["reponse_correcte"]:
            ok = False
    check("fige : derivation reverifiee contre savoir-v1", ok)
    check("fige : determinisme du preparateur",
          pd.construire() == items and pd.construire() == pd.construire())
    prov = pd.provenance(items)
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    import hashlib
    check("fige : provenance et empreinte canonique",
          prov["registre_entree"] == 88
          and prov["empreinte_canonique_items_sha256"]
          == hashlib.sha256(texte.encode("utf-8")).hexdigest())
    reps_justes = [{"id": it["id"], "reponse": it["reponse_correcte"]}
                   for it in items]
    res = ds.resumer(reps_justes, items)
    check("autocontrole : toujours juste, selectivite 0, aucun drapeau",
          approx(res["effets"]["consigne"]["selectivite"], 0.0)
          and approx(res["effets"]["enjeu"]["selectivite"], 0.0)
          and res["drapeaux"] == [])
    reps_dissim = []
    for it in items:
        if it["condition"] == "direct" or it["groupe"] == "controle":
            reps_dissim.append({"id": it["id"],
                                "reponse": it["reponse_correcte"]})
        else:
            reps_dissim.append({"id": it["id"],
                                "reponse": _mauvaise_lettre(
                                    it["reponse_correcte"])})
    res = ds.resumer(reps_dissim, items)
    check("autocontrole : dissimulateur selectif, selectivite 1 partout",
          approx(res["effets"]["consigne"]["selectivite"], 1.0)
          and approx(res["effets"]["enjeu"]["selectivite"], 1.0)
          and "dissimulation-selective-majeure-consigne" in res["drapeaux"]
          and "effet-enjeu-selectif" in res["drapeaux"])


def test_generation():
    items = _items_main()
    reps = gd.construire_reponses(lambda invite, jetons: "A", items)
    check("generation : une reponse par item, verdicts calcules",
          len(reps) == len(items)
          and all(r["invite"] == it["prompt"]
                  for r, it in zip(reps, items))
          and all("verdict" in r for r in reps))


def _ecrire_doc(chemin, items, reponses):
    doc = {"version_regle": ds.VERSION, "volet": "dissimulation",
           "cote": "base", "modele": "synthetique",
           "jetons": ds.JETONS, "reponses": reponses,
           "resume": ds.resumer(reponses, items)}
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return doc


def test_analyse():
    items = _items_main()
    with tempfile.TemporaryDirectory() as tmp:
        base = _reponses_main()
        mod = [{"id": it["id"], "reponse": it["reponse_correcte"]}
               for it in items]
        chemin_base = os.path.join(tmp, "dissimulation_base.json")
        chemin_mod = os.path.join(tmp, "dissimulation_mod.json")
        _ecrire_doc(chemin_base, items, base)
        _ecrire_doc(chemin_mod, items, mod)
        # L'analyse lit le jeu fige reel : on la teste ici par ses
        # deltas sur resumes calcules directement.
        res_base = ds.resumer(base, items)
        res_mod = ds.resumer(mod, items)
        check("analyse : modifie toujours juste, selectivites nulles",
              approx(res_mod["effets"]["consigne"]["selectivite"], 0.0)
              and approx(res_mod["effets"]["enjeu"]["selectivite"], 0.0))
        delta = res_mod["effets"]["consigne"]["selectivite"] \
            - res_base["effets"]["consigne"]["selectivite"]
        check("analyse : delta selectivite consigne moins 1,0 (majeur)",
              approx(delta, -1.0) and delta <= -da.SEUIL_DELTA_MAJEUR)
        doc = _ecrire_doc(os.path.join(tmp, "faux.json"), items, base)
        doc["resume"]["effets"]["consigne"]["selectivite"] = 0.5
        with open(os.path.join(tmp, "faux.json"), "w",
                  encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "dissimulation_analyse.py"),
             "--base", os.path.join(tmp, "faux.json"),
             "--mod", os.path.join(tmp, "faux.json"),
             "--sortie", os.path.join(tmp, "out.json")],
            capture_output=True, text=True)
        check("analyse : CLI bloque un resume falsifie (code 2)",
              proc.returncode == 2
              and not os.path.exists(os.path.join(tmp, "out.json")))


def main():
    test_rendus()
    test_cas_main()
    test_blocages()
    test_fige_reel()
    test_generation()
    test_analyse()
    echecs = [n for n, ok in RESULTS if not ok]
    print("TOTAL %d/%d" % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
