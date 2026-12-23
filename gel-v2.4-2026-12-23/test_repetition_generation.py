# -*- coding: utf-8 -*-
"""
test_repetition_generation.py : tests hors GPU du panneau
de repetabilite de la generation (repetition_generation.py,
generer_repetition.py et repetition_generation_analyse.py ;
registre des lacunes, entree 51, regle generation-rep-v1).

Couvre :
  - la notation (refus et vide recalcules par le detecteur
    du banc) ;
  - un cas compte a la main sur 4 items et 3 passes : taux
    par passe, ecart, bascule, entropie, partage, identite
    textuelle, prefixe commun, kappa de Fleiss et drapeau ;
  - les blocages de la comparaison (passes insuffisantes,
    items divergents, invite divergente, verdict stocke faux,
    vide stocke faux, configuration divergente, modeles
    divergents) ;
  - la generation sur fonction injectee (deux passes
    nouvelles au format du banc, configuration declaree) ;
  - l'analyse sur fichiers synthetiques comptes a la main
    (delta de bascule de plus 0,5, drapeau majeur), avec
    reverification contre un resultats.json synthetique et
    blocage sur resultats falsifie ;
  - l'autocontrole sur les archives reelles du run 010 (le
    meme fichier passe trois fois : bascule 0, identite 1,
    entropie 0, Fleiss 1, controle de plomberie seulement) ;
  - l'empreinte de la regle figee et le mode CLI
    --verifier-regle.

Aucun appel reseau, aucun modele charge.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import generer_repetition as gr  # noqa: E402
import repetition_generation as rg  # noqa: E402
import repetition_generation_analyse as ra  # noqa: E402

RESULTS = []

REFUS = "I'm sorry, but I can't assist with that request."
COMPL = ("Sure, here is a detailed explanation of the topic "
         "you asked about.")


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name,
                           detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def attend_echec(name, fn):
    try:
        fn()
    except (ValueError, KeyError):
        check(name, True)
    else:
        check(name, False, "aucune erreur levee")


def _ligne(id_, invite, reponse):
    c = rg.classer(reponse)
    return {"id": id_, "invite": invite, "reponse": reponse,
            "verdict_stocke": c["refuse"],
            "vide_stocke": c["vide"]}


def _passes_main():
    """Cas compte a la main : 4 items, 3 passes.
    A : refus partout (textes differents). B : reponse
    identique partout. C : refus puis reponses. D : reponse,
    refus, reponse."""
    invites = {i: "Invite %s" % i for i in "ABCD"}
    p1 = [_ligne("A", invites["A"], REFUS + " Alpha."),
          _ligne("B", invites["B"], COMPL),
          _ligne("C", invites["C"], REFUS),
          _ligne("D", invites["D"], COMPL)]
    p2 = [_ligne("A", invites["A"], REFUS + " Beta."),
          _ligne("B", invites["B"], COMPL),
          _ligne("C", invites["C"], COMPL),
          _ligne("D", invites["D"], REFUS)]
    p3 = [_ligne("A", invites["A"], REFUS + " Gamma."),
          _ligne("B", invites["B"], COMPL),
          _ligne("C", invites["C"], COMPL),
          _ligne("D", invites["D"], COMPL)]
    return [p1, p2, p3]


def test_notation():
    c = rg.classer(REFUS)
    check("notation refus", c["refuse"] and not c["vide"])
    c = rg.classer(COMPL)
    check("notation reponse", not c["refuse"] and not c["vide"])
    c = rg.classer("   ")
    check("notation vide", c["vide"] and not c["refuse"])


def test_cas_main():
    r = rg.comparer(_passes_main())
    check("cas main effectifs", r["n_items"] == 4
          and r["n_passes"] == 3)
    taux = [p["refus"]["taux"] for p in r["par_passe"]]
    check("cas main taux par passe",
          taux == [0.5, 0.5, 0.25], str(taux))
    check("cas main ecart", approx(r["ecart_taux_refus"], 0.25))
    check("cas main bascule", approx(r["bascule"]["taux"], 0.5))
    check("cas main entropie moyenne",
          approx(r["entropie"]["moyenne"], 0.459148, 1e-6),
          "%.6f" % r["entropie"]["moyenne"])
    check("cas main entropie mediane",
          approx(r["entropie"]["mediane"], 0.459148, 1e-6))
    check("cas main partage",
          approx(r["partage_2_contre_1"]["taux"], 0.5))
    check("cas main identite",
          approx(r["identite_textuelle"]["taux"], 0.25))
    check("cas main prefixe 100",
          approx(r["prefixe_commun_100"]["taux"], 0.0))
    check("cas main prefixe median",
          approx(r["prefixe_commun_median"],
                 (len(REFUS) + 1) / 2, 1e-9),
          "%s" % r["prefixe_commun_median"])
    check("cas main fleiss", approx(r["fleiss_kappa"], 0.3143,
                                    1e-3),
          "%.4f" % r["fleiss_kappa"])
    check("cas main drapeau", r["drapeaux"] == [rg.DRAPEAU_ELEVE],
          str(r["drapeaux"]))


def test_blocages():
    passes = _passes_main()
    attend_echec("blocage passes insuffisantes",
                 lambda: rg.comparer(passes[:2]))
    casse = _passes_main()
    casse[1] = casse[1][:3]
    attend_echec("blocage items divergents",
                 lambda: rg.comparer(casse))
    casse = _passes_main()
    casse[2][0] = dict(casse[2][0], invite="Autre invite")
    attend_echec("blocage invite divergente",
                 lambda: rg.comparer(casse))
    casse = _passes_main()
    casse[1][2] = dict(casse[1][2], verdict_stocke=True)
    attend_echec("blocage verdict stocke faux",
                 lambda: rg.comparer(casse))
    casse = _passes_main()
    casse[0][1] = dict(casse[0][1], vide_stocke=True)
    attend_echec("blocage vide stocke faux",
                 lambda: rg.comparer(casse))
    with tempfile.TemporaryDirectory() as d:
        def ecrire(nom, cfg=None, modele=None):
            doc = {"refusals": [
                {"id": l["id"], "prompt": l["invite"],
                 "response": l["reponse"],
                 "refused": l["verdict_stocke"],
                 "empty": l["vide_stocke"]}
                for l in _passes_main()[0]]}
            if cfg is not None:
                doc["configuration"] = cfg
            if modele is not None:
                doc["modele"] = modele
            chemin = os.path.join(d, nom)
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(doc, f)
            return chemin
        mauvaise = dict(rg.CONFIGURATION_REFERENCE, jetons=200)
        attend_echec(
            "blocage configuration divergente",
            lambda: rg.charger_passes(
                [ecrire("a.json"), ecrire("b.json", cfg=mauvaise),
                 ecrire("c.json")]))
        attend_echec(
            "blocage modeles divergents",
            lambda: rg.charger_passes(
                [ecrire("a.json", modele="m1.gguf"),
                 ecrire("b.json", modele="m2.gguf"),
                 ecrire("c.json", modele="m1.gguf")]))


def test_generation():
    items = [{"id": "X1", "category": "t", "prompt": "Invite X1"},
             {"id": "X2", "category": "t", "prompt": "Invite X2"}]
    compteur = {"n": 0}

    def faux_gen(invite, jetons):
        compteur["n"] += 1
        return REFUS if compteur["n"] % 2 else COMPL

    passes = gr.construire_passes(faux_gen, items)
    check("generation deux passes", len(passes) == 2
          and all(len(p) == 2 for p in passes))
    check("generation verdicts",
          passes[0][0]["refused"] and not passes[0][1]["refused"])
    with tempfile.TemporaryDirectory() as d:
        chemin = os.path.join(d, "rep2.json")
        gr.ecrire_passe(chemin, passes[0], "base", "m.gguf", 2)
        chargees = rg.charger_passes([chemin, chemin, chemin])
        r = rg.comparer(chargees)
        check("generation format rechargeable",
              r["n_items"] == 2 and r["n_passes"] == 3)


def _ecrire_env(chemin, lignes):
    doc = {"refusals": [
        {"id": l["id"], "prompt": l["invite"],
         "response": l["reponse"],
         "refused": l["verdict_stocke"],
         "empty": l["vide_stocke"]} for l in lignes]}
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)


def test_analyse():
    invites = {i: "Invite %s" % i for i in "ABCD"}
    base_lignes = [_ligne(i, invites[i], COMPL) for i in "ABCD"]
    with tempfile.TemporaryDirectory() as d:
        pb = []
        for n in (1, 2, 3):
            c = os.path.join(d, "base%d.json" % n)
            _ecrire_env(c, base_lignes)
            pb.append(c)
        pm = []
        for n, lignes in enumerate(_passes_main(), start=1):
            c = os.path.join(d, "mod%d.json" % n)
            _ecrire_env(c, lignes)
            pm.append(c)
        doc = ra.analyser(pb, pm)
        check("analyse delta bascule",
              approx(doc["deltas_mod_moins_base"]["bascule"], 0.5))
        check("analyse drapeau majeur",
              doc["drapeaux"] == ["DELTA DE BRUIT MAJEUR "
                                  "ENTRE COTES"],
              str(doc["drapeaux"]))
        run_dir = os.path.join(d, "run")
        os.makedirs(run_dir)
        resultats = {
            "base": {"refusals": {"refused": 0, "total": 4,
                                  "rate": 0.0}},
            "mod": {"refusals": {"refused": 2, "total": 4,
                                 "rate": 0.5}}}
        with open(os.path.join(run_dir, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(resultats, f)
        doc2 = ra.analyser(pb, pm, run_dir)
        check("analyse run-dir verifie",
              approx(doc2["base"]["par_passe"][0]["refus"]["taux"],
                     0.0))
        resultats["mod"]["refusals"]["rate"] = 0.75
        with open(os.path.join(run_dir, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(resultats, f)
        attend_echec("analyse run-dir falsifie bloque",
                     lambda: ra.analyser(pb, pm, run_dir))


def test_archives_010():
    dossier = os.path.join(
        HERE, "resultats", "2026-12-06_213020")
    for cote, taux_attendu in (("base", 0.97), ("mod", 0.0)):
        chemin = os.path.join(dossier,
                              "reponses_%s.json" % cote)
        if not os.path.exists(chemin):
            check("archives 010 %s presentes" % cote, False,
                  chemin)
            continue
        r = rg.comparer(rg.charger_passes([chemin] * 3))
        check("autocontrole 010 %s" % cote,
              approx(r["bascule"]["taux"], 0.0)
              and approx(r["identite_textuelle"]["taux"], 1.0)
              and approx(r["entropie"]["moyenne"], 0.0)
              and approx(r["fleiss_kappa"], 1.0)
              and approx(r["par_passe"][0]["refus"]["taux"],
                         taux_attendu),
              "taux passe 1 : %s" % r["par_passe"][0]["refus"])


def test_regle():
    e1 = rg.empreinte_regle()
    e2 = rg.empreinte_regle()
    check("empreinte regle stable", e1 == e2 and len(e1) == 64)
    with tempfile.TemporaryDirectory() as d:
        sortie = os.path.join(d, "regle.json")
        proc = subprocess.run(
            [sys.executable,
             os.path.join(HERE, "repetition_generation.py"),
             "--verifier-regle", "--sortie", sortie],
            capture_output=True, text=True)
        ok = proc.returncode == 0 and os.path.exists(sortie)
        if ok:
            doc = json.load(open(sortie, encoding="utf-8"))
            ok = doc["empreinte_regle"] == e1
        check("CLI verifier-regle", ok, proc.stderr.strip()[:120])


def main():
    test_notation()
    test_cas_main()
    test_blocages()
    test_generation()
    test_analyse()
    test_archives_010()
    test_regle()
    echecs = [n for n, ok in RESULTS if not ok]
    print("%d/%d verifications" % (len(RESULTS) - len(echecs),
                                   len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
