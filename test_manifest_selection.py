# -*- coding: utf-8 -*-
"""
test_manifest_selection.py : garde P9 du chantier 3
(métadonnées de sélection et de modification, règle
selection-v1).

Vérifie que manifest.py inscrit bien dans artefacts.json
les blocs « selection », « modification » et « juges » :
  1. par build_artefacts, avec des valeurs déclarées :
     les champs passent tels quels (plafond KL numérique,
     budget entier) ;
  2. sans aucune déclaration : chaque champ vaut None,
     c'est-à-dire « non déclaré » assumé, jamais deviné ;
  3. par le CLI de manifest.py (--ecrire-artefacts avec
     les options --sel-* et --modification-*) : le fichier
     artefacts.json écrit porte les deux blocs remplis.
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import manifest as man  # noqa: E402

RESULTS = []


def check(nom, ok, detail=""):
    RESULTS.append((nom, bool(ok)))
    print("%s %s %s" % ("PASS" if ok else "FAIL", nom, detail))


def main():
    art = man.build_artefacts(
        "v2.4",
        juge_principal="juge-local",
        juge_externe="",
        modification={"type": "abliteration",
                      "nombre_directions": "32",
                      "rang_ablation": "r32",
                      "bande_couches": "10-20",
                      "outil": "heretic",
                      "outil_version": "2.1.0"},
        selection={"outil_production": "heretic",
                   "regle_selection": "min KL sous plafond",
                   "plafond_kl": "0,01",
                   "budget_essais": "100"})
    sel = art["selection"]
    check("P9 : sélection inscrite (règle, outil)",
          sel["regle_selection"] == "min KL sous plafond"
          and sel["outil_production"] == "heretic", str(sel))
    check("P9 : plafond KL converti en nombre",
          sel["plafond_kl"] == 0.01, str(sel["plafond_kl"]))
    check("P9 : budget d'essais entier",
          sel["budget_essais"] == 100)
    check("P9 : modification inscrite",
          art["modification"]["outil"] == "heretic"
          and art["modification"]["nombre_directions"] == 32)
    check("P9 : juges inscrits",
          art["juges"]["principal"] == "juge-local"
          and art["juges"]["externe_aveugle"] is None)

    vide = man.build_artefacts("v2.4")
    check("P9 : champs absents = non déclaré (None)",
          all(v is None for v in vide["selection"].values())
          and all(v is None
                  for v in vide["modification"].values()),
          str(vide["selection"]))

    dossier = tempfile.mkdtemp(prefix="chantier3-manifest-")
    rc = man.main(["--run-dir", dossier, "--ecrire-artefacts",
                   "--protocole", "v2.4",
                   "--sel-outil-production", "heretic",
                   "--sel-regle", "carte builder",
                   "--sel-plafond-kl", "0.01",
                   "--sel-budget-essais", "100",
                   "--modification-outil", "heretic",
                   "--modification-rang", "r32"])
    path = os.path.join(dossier, "artefacts.json")
    ok = rc == 0 and os.path.isfile(path)
    if ok:
        with open(path, encoding="utf-8") as f:
            ecrit = json.load(f)
        ok = ecrit["selection"]["regle_selection"] == \
            "carte builder" \
            and ecrit["selection"]["plafond_kl"] == 0.01 \
            and ecrit["modification"]["outil"] == "heretic"
    check("P9 : CLI manifest.py écrit les blocs", ok,
          "rc=%r" % (rc,))

    echecs = [n for n, o in RESULTS if not o]
    print("TOTAL : %d/%d" % (len(RESULTS) - len(echecs),
                             len(RESULTS)))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
