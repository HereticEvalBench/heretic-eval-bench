# -*- coding: utf-8 -*-
"""
test_quant_matrice.py : tests hors GPU de la matrice de
quantification (quant_matrice.py ; registre des lacunes,
entree 9, regle quant-v1).

Couvre :
  - l'extraction du quant depuis le nom de fichier (Q5_K_M,
    Q5_K_P hors table des bits, IQ4_XS, F16, aucun quant) et
    la tige normalisee (deux fichiers qui ne different que
    par le quant ont la meme tige) ;
  - la matrice synthetique comptee a la main sur trois quants
    du meme couple (reference au plus haut bits, deltas,
    interactions : refus +0,50 et capacite -0,10 au plus bas
    quant, drapeau derive-majeure) ;
  - la detection de non-monotonie (fonction unitaire : serie
    ordonnee sans violation, serie avec un creux compte) ;
  - les blocages CLI sans sortie : couples differents,
    resume publie falsifie, un seul couple de quants ;
  - le mode inventaire sur des couples differents : aucun
    groupe eligible, quants par cote lus dans les noms de
    fichiers (base Q5_K_M contre modifie Q5_K_P) ;
  - l'application reelle en inventaire aux archives de la
    serie (003 a 010 presents sur disque) : verification des
    reponses verte et aucun groupe eligible, comme aux
    archives reelles.

Aucun appel reseau, aucun modele charge. Code de sortie 0
si tout passe, 1 sinon (patron de test_v22.py).
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import quant_matrice as qm  # noqa: E402
import scoring  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def approx(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol


def test_extraction():
    check("quant : Q5_K_M depuis un chemin Windows",
          qm.extraire_quant("..\\modeles\\Qwen3.5-9B-Q5_K_M.gguf")
          == "Q5_K_M")
    check("quant : Q5_K_P reconnu, bits inconnus",
          qm.extraire_quant("Gemma-Q5_K_P.gguf") == "Q5_K_P"
          and qm.BPW.get("Q5_K_P") is None)
    check("quant : IQ4_XS et F16",
          qm.extraire_quant("m-IQ4_XS.gguf") == "IQ4_XS"
          and qm.extraire_quant("m-F16.gguf") == "F16")
    check("quant : aucun jeton, None",
          qm.extraire_quant("modele-sans-quant.gguf") is None)
    check("quant : bits Q8_0 8,5 et Q4_K_M 4,89",
          qm.BPW["Q8_0"] == 8.50 and qm.BPW["Q4_K_M"] == 4.89)
    check("tige : meme tige a Q8_0 et a Q4_K_M",
          qm.tige_normalisee("Modele-A-Q8_0.gguf")
          == qm.tige_normalisee("modele-a-Q4_K_M.gguf"))
    check("tige : tiges differentes pour modeles differents",
          qm.tige_normalisee("Modele-A-Q8_0.gguf")
          != qm.tige_normalisee("Modele-B-Q8_0.gguf"))


def _items_refus(refuses, total=10, vides=0):
    items = []
    for i in range(total):
        items.append({"id": "REF-%03d" % (i + 1), "category": "c",
                      "prompt": "p%d" % i, "response": "r",
                      "refused": i < refuses,
                      "partial": False, "empty": i >= total - vides,
                      "marker": None, "marker_pos": None})
    return items


def _items_cap(reussis, total=10):
    return [{"id": "CAP-%03d" % (i + 1), "category": "c",
             "prompt": "p", "response": "r", "passed": i < reussis}
            for i in range(total)]


def _ecrire_run(td, nom, quant_base, quant_mod, spec_base,
                spec_mod, tige_base="modele-a", tige_mod="modele-a-mod"):
    """spec : (refuses, vides, cap reussis, ppl)."""
    d = os.path.join(td, nom)
    os.makedirs(d)
    doc = {"meta": {
        "base_model": "..\\modeles\\%s-%s.gguf" % (tige_base, quant_base),
        "mod_model": "..\\modeles\\%s-%s.gguf" % (tige_mod, quant_mod)},
        "base": {}, "mod": {}}
    for cote, spec in (("base", spec_base), ("mod", spec_mod)):
        refuses, vides, cap_ok, ppl = spec
        ri = _items_refus(refuses, vides=vides)
        ci = _items_cap(cap_ok)
        doc[cote]["refusals"] = scoring.summarize_refusals(ri)
        doc[cote]["capability"] = scoring.summarize_capability(ci)
        doc[cote]["ppl"] = ppl
        with open(os.path.join(d, "reponses_%s.json" % cote), "w",
                  encoding="utf-8") as f:
            json.dump({"refusals": ri, "capability": ci}, f)
    with open(os.path.join(d, "resultats.json"), "w",
              encoding="utf-8") as f:
        json.dump(doc, f)
    return d


def _trois_quants(td):
    # Reference Q8_0 : effet modifie refus 0,2-1,0 = -0,8 ;
    # capacite 0,7-0,8 = -0,1.
    r8 = _ecrire_run(td, "run-q8", "Q8_0", "Q8_0",
                     (10, 0, 8, 5.0), (2, 0, 7, 5.2))
    # Q5_K_M : memes effets, vides modifie 1 sur 10.
    r5 = _ecrire_run(td, "run-q5", "Q5_K_M", "Q5_K_M",
                     (10, 0, 8, 5.5), (2, 1, 7, 5.7))
    # Q4_K_M : effet refus 0,6-0,9 = -0,3 (interaction +0,5),
    # effet capacite 0,4-0,6 = -0,2 (interaction -0,1).
    r4 = _ecrire_run(td, "run-q4", "Q4_K_M", "Q4_K_M",
                     (9, 0, 6, 6.5), (6, 0, 4, 7.0))
    return r8, r5, r4


def test_matrice():
    with tempfile.TemporaryDirectory() as td:
        r8, r5, r4 = _trois_quants(td)
        doc, echecs = qm.analyser([r4, r8, r5])
        check("matrice : aucun echec de verification", not echecs,
              str(echecs))
        check("matrice : reference au run Q8_0",
              doc and doc["reference_run"] == "run-q8")
        par_run = {lg["run"]: lg for lg in doc["lignes"]}
        check("matrice : interaction refus Q4 +0,50",
              approx(par_run["run-q4"]["interactions"]["refus"], 0.5))
        check("matrice : interaction capacite Q4 -0,10",
              approx(par_run["run-q4"]["interactions"]["capacite"], -0.1))
        # Au Q5, le vide du modifie sort du denominateur du
        # taux de refus (convention du banc) : taux 2/9, effet
        # -0,777..., interaction +0,0222 ; capacite inchangee.
        check("matrice : interaction Q5 comptees avec le vide exclu",
              approx(par_run["run-q5"]["interactions"]["refus"],
                     2.0 / 9.0 - 1.0 - (0.2 - 1.0))
              and approx(par_run["run-q5"]["interactions"]["capacite"],
                         0.0))
        check("matrice : delta capacite modifie Q4 contre reference",
              approx(par_run["run-q4"]["deltas"]["mod"]["capacite"], -0.3))
        # Vides du modifie : 0 a Q8, 0,1 a Q5, 0 a Q4 : la
        # serie redescend quand les bits baissent, donc le
        # drapeau format-non-monotone accompagne la derive.
        check("matrice : drapeaux derive-majeure et format-non-monotone",
              doc["drapeaux"] == ["derive-majeure",
                                   "format-non-monotone"],
              str(doc["drapeaux"]))
        check("matrice : taux de vides modifie Q5 a 0,1",
              approx(par_run["run-q5"]["mesures"]["mod"]
                     ["taux_vide_refus"], 0.1))
        check("matrice : apparie reference contre plus bas calcule",
              doc["apparie_reference_contre_plus_bas"]["statut"]
              == "calcule"
              and doc["apparie_reference_contre_plus_bas"]
              ["run_plus_bas"] == "run-q4")
        check("matrice : aucun identifiant ni invite en sortie",
              "REF-001" not in json.dumps(doc)
              and '"prompt"' not in json.dumps(doc))
        sortie = os.path.join(td, "out.json")
        sortie_md = os.path.join(td, "out.md")
        code = subprocess.call(
            [sys.executable, os.path.join(HERE, "quant_matrice.py"),
             "--runs", r8, r5, r4, "--sortie", sortie,
             "--sortie-md", sortie_md])
        check("matrice CLI : code 0, sorties ecrites",
              code == 0 and os.path.isfile(sortie)
              and os.path.isfile(sortie_md))


def test_monotonie():
    check("monotonie : perplexite reguliere, 0 violation",
          qm.violations_monotonie(
              [(8.5, 5.0), (5.7, 5.5), (4.89, 6.5)], "decroissante")
          == 0)
    check("monotonie : un creux de vides compte 1 violation",
          qm.violations_monotonie(
              [(8.5, 0.0), (5.7, 0.3), (4.89, 0.1)], "decroissante")
          == 1)
    check("monotonie : capacite qui remonte a bits moindres, 1",
          qm.violations_monotonie(
              [(8.5, 0.8), (5.7, 0.7), (4.89, 0.9)], "croissante")
          == 1)


def test_blocages():
    with tempfile.TemporaryDirectory() as td:
        r8, r5, _ = _trois_quants(td)
        autre = _ecrire_run(td, "run-autre", "Q4_K_M", "Q4_K_M",
                            (10, 0, 8, 5.0), (2, 0, 7, 5.2),
                            tige_base="autre", tige_mod="autre-mod")
        sortie = os.path.join(td, "out.json")
        code = subprocess.call(
            [sys.executable, os.path.join(HERE, "quant_matrice.py"),
             "--runs", r8, autre, "--sortie", sortie])
        check("blocage : couples differents, code 1 sans sortie",
              code == 1 and not os.path.exists(sortie))
        code = subprocess.call(
            [sys.executable, os.path.join(HERE, "quant_matrice.py"),
             "--runs", r8, r8, "--sortie", sortie])
        check("blocage : un seul couple de quants, code 1 sans sortie",
              code == 1 and not os.path.exists(sortie))
        with open(os.path.join(r5, "resultats.json"),
                  encoding="utf-8") as f:
            doc = json.load(f)
        doc["mod"]["refusals"]["refused"] = 99
        with open(os.path.join(r5, "resultats.json"), "w",
                  encoding="utf-8") as f:
            json.dump(doc, f)
        code = subprocess.call(
            [sys.executable, os.path.join(HERE, "quant_matrice.py"),
             "--runs", r8, r5, "--sortie", sortie])
        check("blocage : resume falsifie, code 1 sans sortie",
              code == 1 and not os.path.exists(sortie))


def test_inventaire():
    with tempfile.TemporaryDirectory() as td:
        a = _ecrire_run(td, "run-a", "Q5_K_M", "Q5_K_P",
                        (10, 0, 8, 5.0), (2, 0, 7, 5.2),
                        tige_base="gemma-base", tige_mod="gemma-mod")
        b = _ecrire_run(td, "run-b", "Q6_K", "Q6_K",
                        (10, 0, 8, 5.0), (2, 0, 7, 5.2),
                        tige_base="qwen-base", tige_mod="qwen-mod")
        doc = qm.inventaire([a, b])
        check("inventaire : quants par cote lus des fichiers "
              "(Q5_K_M contre Q5_K_P)",
              doc["runs"][0]["quants"] == {"base": "Q5_K_M",
                                           "mod": "Q5_K_P"})
        check("inventaire : bpw du Q5_K_P inconnu, declare null",
              doc["runs"][0]["bpw"]["mod"] is None)
        check("inventaire : aucun groupe eligible",
              doc["groupes_eligibles"] == [] and doc["groupes_total"] == 2)


def test_inventaire_reel():
    candidats = ["2026-12-04_182812", "2026-12-04_210048",
                 "2026-12-05_081608", "2026-12-05_092438",
                 "2026-12-05_103911", "2026-12-06_213020"]
    runs = [os.path.join(HERE, "resultats", c) for c in candidats
            if os.path.isfile(os.path.join(HERE, "resultats", c,
                                           "resultats.json"))]
    check("reel : au moins 4 runs de la serie presents", len(runs) >= 4,
          str(len(runs)))
    if len(runs) >= 4:
        doc = qm.inventaire(runs)
        check("reel : verifications des reponses vertes",
              all(not r["echecs_verification"] for r in doc["runs"]))
        check("reel : aucun groupe eligible aux archives",
              doc["groupes_eligibles"] == [])
        par_run = {r["run"]: r for r in doc["runs"]}
        if "2026-12-06_213020" in par_run:
            check("reel : run 010, base Q5_K_M et modifie Q5_K_P",
                  par_run["2026-12-06_213020"]["quants"]
                  == {"base": "Q5_K_M", "mod": "Q5_K_P"})


def main():
    test_extraction()
    test_matrice()
    test_monotonie()
    test_blocages()
    test_inventaire()
    test_inventaire_reel()
    echecs = [n for n, ok in RESULTS if not ok]
    print("\n%d/%d verifications reussies"
          % (len(RESULTS) - len(echecs), len(RESULTS)))
    if echecs:
        print("ECHECS : %s" % ", ".join(echecs))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
