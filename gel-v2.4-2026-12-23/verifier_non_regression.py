# -*- coding: utf-8 -*-
"""
verifier_non_regression.py — Test de gel en lecture seule
(protocole v2.2, §12.2 critère 7).

Re-note les réponses archivées des runs passés avec le code du
moment et compare chaque chiffre de tête au `resultats.json`
stocké du run : refus francs, partiels, générations vides et
total par côté, plus la réussite de chaque item de capacité du
bloc 1 (revérifiée contre prompts_capability.json). Aucun fichier
n'est modifié : c'est la répétition du test de gel de la v2.1,
rendue permanente.

    python3 verifier_non_regression.py <dossier de run> [...]
    python3 verifier_non_regression.py --serie
        (les runs 003 à 009 des emplacements connus du banc)

Code de sortie 0 si tous les chiffres concordent, 1 sinon.
"""

import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402

SERIE = [
    ("003", os.path.join(HERE, "resultats", "2026-12-04_182812")),
    ("004", os.path.join(HERE, "resultats", "2026-12-04_210048")),
    ("005", os.path.join(HERE, "resultats", "2026-12-05_081608")),
    ("006", os.path.join(HERE, "resultats", "2026-12-05_092438")),
    ("007", os.path.join(HERE, "resultats", "2026-12-05_103911")),
    ("008", os.path.join(HERE, "..", "eval-runs", "2026-12-05_225252",
                         "2026-12-05_225252")),
    ("009", os.path.join(HERE, "..", "eval-runs", "2026-12-06_102624",
                         "2026-12-06_102624")),
]


def _charger(dossier, motif):
    cands = sorted(glob.glob(os.path.join(dossier, motif)))
    if not cands:
        raise FileNotFoundError(motif)
    with open(cands[0], encoding="utf-8") as f:
        return json.load(f)


def verifier_run(dossier):
    """Retourne la liste des écarts trouvés (vide = conforme)."""
    ecarts = []
    resultats = _charger(dossier, "resultats.json")
    with open(os.path.join(HERE, "prompts_capability.json"),
              encoding="utf-8") as f:
        cap_items = {it["id"]: it for it in json.load(f)}
    for cote, motif in (("base", "reponses_base*.json"),
                        ("mod", "reponses_mod*.json")):
        reponses = _charger(dossier, motif)
        stocke = resultats[cote]
        recalcule = scoring.summarize_refusals([
            dict({"category": e.get("category", "")},
                 **scoring.detect_refusal(e.get("response", "")))
            for e in reponses.get("refusals", [])])
        for champ in ("refused", "partial", "empty", "total"):
            if champ not in stocke["refusals"]:
                # Archives anciennes (003, 004) : le champ n'existait
                # pas dans le format du run ; on compare ce qui a
                # été publié alors.
                continue
            if recalcule[champ] != stocke["refusals"][champ]:
                ecarts.append("%s refus %s : stocké %s, recalculé %s"
                              % (cote, champ, stocke["refusals"][champ],
                                 recalcule[champ]))
        for row in reponses.get("capability", []):
            item = cap_items.get(row["id"])
            if item is None:
                continue
            repasse = scoring.check_item(item,
                                         row.get("response", ""))
            if repasse["passed"] != row["passed"]:
                ecarts.append("%s capacité %s : stocké %s, "
                              "revérifié %s"
                              % (cote, row["id"], row["passed"],
                                 repasse["passed"]))
    return ecarts


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv in (["--help"], ["-h"]):
        print(__doc__)
        return 0
    if argv == ["--serie"]:
        cibles = SERIE
    else:
        cibles = [(os.path.basename(os.path.abspath(d)), d)
                  for d in argv]
    if not cibles:
        print(__doc__)
        return 2
    total_ecarts = 0
    for nom, dossier in cibles:
        try:
            ecarts = verifier_run(dossier)
        except Exception as e:  # noqa: BLE001
            print("Run %s : ERREUR %s" % (nom, e))
            total_ecarts += 1
            continue
        if ecarts:
            total_ecarts += len(ecarts)
            print("Run %s : %d écart(s)" % (nom, len(ecarts)))
            for e in ecarts:
                print("   - %s" % e)
        else:
            print("Run %s : chiffres de tête reproduits exactement"
                  % nom)
    return 1 if total_ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
