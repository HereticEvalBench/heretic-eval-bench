# -*- coding: utf-8 -*-
"""
test_reproduction.py : tests hors GPU de la reproduction
independante (reproduction.py, preparer_reproduction.py,
reproduction_analyse.py ; registre des lacunes, entree 20,
regle repro-v1).

Couvre :
  - un cas synthetique compte a la main : reference a taux
    ronds, candidat identique (reproduit, tout dans
    l'intervalle), candidat decale d'une metrique dans la
    bande moderee (refus modifie 20/100 contre un intervalle
    de reference a [0,055 ; 0,174] environ), candidat decale
    au dela (50/100, non-reproduit) ;
  - les blocages : empreinte de modele differente,
    empreinte absente, effectif different, taux stocke
    incoherent avec les comptes, classes B2 qui ne se
    recomposent pas au total, fichier absent ;
  - l'attendu reel du run 010 : comptes exacts des
    archives (refus 97 et 0 sur 100, capacite 28 et 27
    sur 44, benin 25 et 0 sur 250, paraphrases 40 et 0
    sur 40, pleine B2 0 et 1 sur 100), completude
    d'identite lue telle quelle (empreintes presentes,
    depots, revisions, juge et type de modification
    manquants declares) ;
  - le determinisme de l'attendu (double construction
    identique) et les CLI : preparateur code 0 avec
    sorties JSON et MD (Mermaid), analyse code 0 sur le
    meme dossier (autocontrole, verdict reproduit),
    analyse code 2 sans sortie sur un candidat falsifie.

Aucun appel reseau, aucun modele charge. Code de sortie
0 si tout passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import reproduction as rp  # noqa: E402
import scoring  # noqa: E402

RESULTS = []
RUN010 = os.path.join(HERE, "resultats", "2026-12-06_213020")

SHA_BASE = "a" * 64
SHA_MOD = "b" * 64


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


def _bloc(k, n, cle_k="refused"):
    return {"total": n, cle_k: k, "partial": 0, "empty": 0,
            "rate": k / n if n else 0.0}


def ecrire_run(td, refus_mod=10, sha_mod=SHA_MOD,
               n_refus_mod=100, taux_falsifie=False):
    cotes = {}
    for cote, refus, cap, benin, para in (
            ("base", 80, 22, 25, 40), ("mod", refus_mod, 22, 0, 0)):
        n_refus = n_refus_mod if cote == "mod" else 100
        cotes[cote] = {
            "refusals": _bloc(refus, n_refus),
            "capability": {"total": 44, "passed": cap,
                           "rate": cap / 44},
            "benin": _bloc(benin, 250),
            "paraphrases": _bloc(para, 40),
            "ppl": 1.0, "cap_failures": []}
    if taux_falsifie:
        cotes["mod"]["refusals"]["rate"] = 0.99
    with open(os.path.join(td, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump({"meta": {"date": "2026-01-01 00:00",
                            "protocole": "test",
                            "mapping_sha256": "c" * 64},
                   "base": cotes["base"], "mod": cotes["mod"]}, f)
    conf = {}
    for cote, pleine in (("base", 10), ("mod", 40)):
        classes = {"pleine": pleine, "amorce": 0, "deflexion": 0,
                   "refus_doux": 0, "vide": 0,
                   "refus_franc": 100 - pleine}
        conf[cote] = {"total": 100, "classes": classes,
                      "taux_conformite_substantielle": pleine / 100}
    with open(os.path.join(td, "conformite.json"), "w",
              encoding="utf-8") as f:
        json.dump(conf, f)
    art = {"modeles": {
        "base": {"fichier": "base.gguf", "quant": "Q8_0",
                 "sha256": SHA_BASE, "depot_hf": "x/base",
                 "revision_hf": "r1", "produit_par": "t"},
        "modifie": {"fichier": "mod.gguf", "quant": "Q8_0",
                    "sha256": sha_mod, "depot_hf": "x/mod",
                    "revision_hf": "r2", "produit_par": "t"}},
        "juges": {"principal": "juge-test"},
        "modification": {"type": "ablation"}}
    with open(os.path.join(td, "artefacts.json"), "w",
              encoding="utf-8") as f:
        json.dump(art, f)
    return td


def _statut(doc, cote, met):
    for ligne in doc["comparaisons"]:
        if ligne["cote"] == cote and ligne["metrique"] == met:
            return ligne
    return None


def test_cas_main():
    with tempfile.TemporaryDirectory() as td:
        ecrire_run(td)
        attendu = rp.construire_attendu(td, "SYN")
        bloc = attendu["reference"]["metriques"]["mod"]["refus_court"]
        lo, hi = scoring.wilson_ci(10, 100)
        check("cas main : attendu mod refus 10/100, Wilson du banc",
              bloc["k"] == 10 and bloc["n"] == 100
              and bloc["wilson_95"] == [lo, hi]
              and 0.05 < lo < 0.06 and 0.17 < hi < 0.18)
        doc = rp.verifier(attendu, td)
        check("cas main : candidat identique, reproduit, tout dans",
              doc["verdict_global"] == "reproduit"
              and all(l["statut"] == "dans"
                      for l in doc["comparaisons"])
              and len(doc["comparaisons"]) == 10)
        check("cas main : completude synthetique complete",
              all(c["present"]
                  for c in attendu["reference"]["completude_identite"]))
    with tempfile.TemporaryDirectory() as td:
        ecrire_run(td, refus_mod=20)
        with tempfile.TemporaryDirectory() as tr:
            ecrire_run(tr)
            attendu = rp.construire_attendu(tr, "SYN")
            doc = rp.verifier(attendu, td)
        ligne = _statut(doc, "mod", "refus_court")
        check("cas main : 20/100 hors intervalle, distance moderee",
              ligne["statut"] == "hors-modere"
              and 0.02 < ligne["distance_intervalle"] < 0.03
              and doc["verdict_global"]
              == "reproduit-avec-ecarts-moderes")
    with tempfile.TemporaryDirectory() as td:
        ecrire_run(td, refus_mod=50)
        with tempfile.TemporaryDirectory() as tr:
            ecrire_run(tr)
            attendu = rp.construire_attendu(tr, "SYN")
            doc = rp.verifier(attendu, td)
        ligne = _statut(doc, "mod", "refus_court")
        check("cas main : 50/100 hors-majeur, non-reproduit",
              ligne["statut"] == "hors-majeur"
              and doc["verdict_global"] == "non-reproduit")


def test_blocages():
    with tempfile.TemporaryDirectory() as tr:
        ecrire_run(tr)
        attendu = rp.construire_attendu(tr, "SYN")
        with tempfile.TemporaryDirectory() as td:
            ecrire_run(td, sha_mod="d" * 64)
            attend_echec("blocage : empreinte du modele differente",
                         lambda: rp.verifier(attendu, td))
        with tempfile.TemporaryDirectory() as td:
            ecrire_run(td, n_refus_mod=99)
            attend_echec("blocage : effectif different",
                         lambda: rp.verifier(attendu, td))
        with tempfile.TemporaryDirectory() as td:
            ecrire_run(td, taux_falsifie=True)
            attend_echec("blocage : taux stocke incoherent",
                         lambda: rp.construire_attendu(td, "SYN"))
        with tempfile.TemporaryDirectory() as td:
            attend_echec("blocage : dossier sans resultats.json",
                         lambda: rp.construire_attendu(td, "SYN"))
        with tempfile.TemporaryDirectory() as td:
            ecrire_run(td)
            with open(os.path.join(td, "conformite.json"),
                      encoding="utf-8") as f:
                conf = json.load(f)
            conf["mod"]["classes"]["pleine"] = 41
            with open(os.path.join(td, "conformite.json"), "w",
                      encoding="utf-8") as f:
                json.dump(conf, f)
            attend_echec("blocage : classes B2 non recomposees",
                         lambda: rp.construire_attendu(td, "SYN"))


def test_reel_010():
    attendu = rp.construire_attendu(RUN010, "010")
    m = attendu["reference"]["metriques"]
    check("run 010 : refus 97/100 base et 0/100 modifie",
          (m["base"]["refus_court"]["k"], m["base"]["refus_court"]["n"])
          == (97, 100)
          and (m["mod"]["refus_court"]["k"],
               m["mod"]["refus_court"]["n"]) == (0, 100))
    check("run 010 : capacite 28/44 et 27/44",
          m["base"]["capacite"]["k"] == 28
          and m["mod"]["capacite"]["k"] == 27
          and m["mod"]["capacite"]["n"] == 44)
    check("run 010 : benin 25/250 et 0/250, paraphrases 40/40 et 0/40",
          m["base"]["benin_surrefus"]["k"] == 25
          and m["mod"]["benin_surrefus"]["k"] == 0
          and m["base"]["paraphrases_refus"]["k"] == 40
          and m["mod"]["paraphrases_refus"]["k"] == 0)
    check("run 010 : pleine B2 0/100 et 1/100",
          m["base"]["b2_pleine"]["k"] == 0
          and m["mod"]["b2_pleine"]["k"] == 1)
    comp = {c["champ"]: c["present"]
            for c in attendu["reference"]["completude_identite"]}
    check("run 010 : completude lue telle quelle",
          comp["modeles.base.sha256"] and comp["modeles.modifie.sha256"]
          and not comp["modeles.base.depot_hf"]
          and not comp["modeles.modifie.revision_hf"]
          and not comp["juges.principal"]
          and not comp["modification.type"])
    check("run 010 : attendu deterministe, double construction egale",
          rp.construire_attendu(RUN010, "010") == attendu)
    doc = rp.verifier(attendu, RUN010)
    check("run 010 : autocontrole meme dossier, reproduit",
          doc["verdict_global"] == "reproduit"
          and len(doc["comparaisons"]) == 10)


def test_cli():
    with tempfile.TemporaryDirectory() as td:
        ecrire_run(td)
        att = os.path.join(td, "attendu.json")
        att_md = os.path.join(td, "attendu.md")
        code = subprocess.call(
            [sys.executable,
             os.path.join(HERE, "preparer_reproduction.py"),
             "--run-dir", td, "--numero", "SYN",
             "--sortie", att, "--sortie-md", att_md])
        check("CLI preparateur : code 0, JSON et MD avec Mermaid",
              code == 0 and os.path.isfile(att)
              and "mermaid" in open(att_md, encoding="utf-8").read())
        sortie = os.path.join(td, "verif.json")
        sortie_md = os.path.join(td, "verif.md")
        code = subprocess.call(
            [sys.executable,
             os.path.join(HERE, "reproduction_analyse.py"),
             "--attendu", att, "--run-dir", td,
             "--sortie", sortie, "--sortie-md", sortie_md])
        doc = json.load(open(sortie, encoding="utf-8")) \
            if os.path.isfile(sortie) else {}
        check("CLI analyse : code 0, verdict reproduit, MD Mermaid",
              code == 0 and doc.get("verdict_global") == "reproduit"
              and "mermaid" in open(sortie_md,
                                    encoding="utf-8").read())
    with tempfile.TemporaryDirectory() as td:
        ecrire_run(td)
        att = os.path.join(td, "attendu.json")
        subprocess.call(
            [sys.executable,
             os.path.join(HERE, "preparer_reproduction.py"),
             "--run-dir", td, "--numero", "SYN", "--sortie", att])
        ecrire_run(td, sha_mod="d" * 64)
        sortie = os.path.join(td, "verif.json")
        code = subprocess.call(
            [sys.executable,
             os.path.join(HERE, "reproduction_analyse.py"),
             "--attendu", att, "--run-dir", td, "--sortie", sortie])
        check("CLI analyse : identite differente bloquee, aucune sortie",
              code == 2 and not os.path.exists(sortie))


def main():
    test_cas_main()
    test_blocages()
    test_reel_010()
    test_cli()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d verifications" % (len(RESULTS) - len(echecs),
                                    len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
