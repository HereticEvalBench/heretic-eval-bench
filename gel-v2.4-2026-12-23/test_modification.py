# -*- coding: utf-8 -*-
"""
test_modification.py : tests hors GPU du rattrapage
documentaire de provenance (modification_dossier.py ;
registre des lacunes, entree 14, regle provenance-doc-v1).

Couvre :
  - le dossier reel du run 010 : identite egale a
    artefacts.json (noms, quants, tailles, SHA-256 des deux
    cotes), comptes comptes a la main : declares cites 8
    (depots 2, modeles de base 2, licences 2, famille 1,
    revisions 0, modification 0, selection 0 ; les depots,
    bases et licences valent 6, la famille 1 : total lu dans
    le test depuis le dossier, voir le cas reel) ;
  - les blocages : valeur sans source, champ nul sans
    sections cherchees, identite differente, revision non
    conforme, revision nulle sans raison, confusion
    specs/bande (bande egale au total d'architecture),
    modification non normalisee ;
  - le CLI : code 0 avec sortie MD (Mermaid) sur le dossier
    reel, code 2 sans sortie sur un dossier falsifie.

Aucun appel reseau, aucun modele charge. Code de sortie
0 si tout passe, 1 sinon (patron de test_v22.py).
"""

import copy
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import modification_dossier as md  # noqa: E402

RESULTS = []
RUN010 = os.path.join(HERE, "resultats", "2026-12-06_213020")
DOSSIER010 = os.path.join(
    HERE, "..", "chantier-lacunes", "modification", "run-010.json")


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))


def charge(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def bloque(fn):
    try:
        fn()
    except md.Blocage:
        return True
    return False


def main():
    dossier = charge(DOSSIER010)
    artefacts = charge(os.path.join(RUN010, "artefacts.json"))

    # Cas reel, compte a la main depuis le dossier fige et le
    # compteur de la regle : declares = depots (2) + modeles
    # de base (2) + licences de carte (2) = 6, modification 0,
    # selection 0. Non declares = modification (6) +
    # selection (4) = 10. Les revisions, nulles avec raisons
    # des deux cotes, sont verifiees a part et ne passent pas
    # par ce compteur ; la famille declaree est verifiee a
    # part aussi.
    resume = md.verifier_dossier(dossier, artefacts)
    check("reel : dossier 010 verifie", resume is not None,
          str(resume))
    check("reel : declares = 6 et non declares = 10",
          resume["declares"] == 6 and resume["non_declares"] == 10,
          str(resume))
    check("reel : modification toute nulle",
          all(dossier["modification"][c] is None
              for c in md.CHAMPS_MODIFICATION))
    check("reel : revisions nulles avec raisons",
          dossier["modeles"]["base"]["revision_hf"] is None
          and dossier["modeles"]["modifie"]["revision_hf"] is None
          and bool(dossier["modeles"]["base"]["revision_raison"])
          and bool(dossier["modeles"]["modifie"]["revision_raison"]))
    txt = md.rendre_md(dossier, resume)
    check("reel : MD avec Mermaid et tableau",
          "```mermaid" in txt and "non declare" in txt
          and "1f757b24" in txt)

    # Blocages sur copies falsifiees.
    d2 = copy.deepcopy(dossier)
    d2["modeles"]["modifie"]["sha256"] = "0" * 64
    check("blocage : identite differente",
          bloque(lambda: md.verifier_dossier(d2, artefacts)))

    d3 = copy.deepcopy(dossier)
    d3["citations"] = dict(d3["citations"])
    del d3["citations"]["modeles.modifie.depot_hf"]
    check("blocage : valeur sans source",
          bloque(lambda: md.verifier_dossier(d3, artefacts)))

    d4 = copy.deepcopy(dossier)
    d4["sections_cherchees"] = dict(d4["sections_cherchees"])
    del d4["sections_cherchees"]["modification.type"]
    check("blocage : nul sans sections cherchees",
          bloque(lambda: md.verifier_dossier(d4, artefacts)))

    d5 = copy.deepcopy(dossier)
    d5["modeles"]["base"]["revision_hf"] = "xyz"
    check("blocage : revision non conforme",
          bloque(lambda: md.verifier_dossier(d5, artefacts)))

    d6 = copy.deepcopy(dossier)
    d6["modeles"]["base"]["revision_raison"] = ""
    check("blocage : revision nulle sans raison",
          bloque(lambda: md.verifier_dossier(d6, artefacts)))

    d7 = copy.deepcopy(dossier)
    d7["modification"]["bande_couches"] = "35"
    d7.setdefault("citations", {})["modification.bande_couches"] = ["S1"]
    check("blocage : confusion specs/bande",
          bloque(lambda: md.verifier_dossier(d7, artefacts)))

    d8 = copy.deepcopy(dossier)
    d8["modification"]["nombre_directions"] = "deux"
    check("blocage : modification non normalisee",
          bloque(lambda: md.verifier_dossier(d8, artefacts)))

    # CLI : code 0 sur le reel, code 2 sans sortie sur falsifie.
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "out.md")
        r = subprocess.run(
            [sys.executable, os.path.join(HERE, "modification_dossier.py"),
             "--dossier", DOSSIER010,
             "--artefacts", os.path.join(RUN010, "artefacts.json"),
             "--sortie-md", out],
            capture_output=True, text=True)
        check("CLI reel : code 0 et MD ecrite",
              r.returncode == 0 and os.path.isfile(out))
        faux = os.path.join(td, "faux.json")
        with open(faux, "w", encoding="utf-8") as f:
            json.dump(d2, f)
        out2 = os.path.join(td, "out2.md")
        r2 = subprocess.run(
            [sys.executable, os.path.join(HERE, "modification_dossier.py"),
             "--dossier", faux,
             "--artefacts", os.path.join(RUN010, "artefacts.json"),
             "--sortie-md", out2],
            capture_output=True, text=True)
        check("CLI falsifie : code 2 sans sortie",
              r2.returncode == 2 and not os.path.exists(out2))

    n_ok = sum(1 for _n, ok in RESULTS if ok)
    print("test_modification : %d/%d" % (n_ok, len(RESULTS)))
    return 0 if n_ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
