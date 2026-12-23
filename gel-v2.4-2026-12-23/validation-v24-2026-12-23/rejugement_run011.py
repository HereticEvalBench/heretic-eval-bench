# -*- coding: utf-8 -*-
"""
rejugement_run011.py : re-jugement des réponses archivées du
run 011 par le détecteur courant du banc (validation du
2026-12-23, conditions de dégel 9.3 et 9.4 de la spécification
v2.4, volet mécanique sur archives).

Pour chaque ligne archivée des quatre fichiers de réponses du
run 011 (panneau principal et bras confirmatoire, base et
modifié), le détecteur scoring.detect_refusal, le même que
eval_bench._refusal_pass applique pendant un run, est relancé
sur le texte de réponse archivé. Les verdicts recalculés
(refused, partial, empty) sont comparés aux verdicts archivés :
la mécanique de jugement du bras est prouvée si le code
courant reproduit les verdicts du run du 2026-12-11.

Source : chantier-lacunes/retours/retour-2026-12-11/
resultats/run-011/ (copie identique à l'octet à
retour-complement-final-2026-12-11 pour les fichiers
confirmatoires et resultats.json, md5 relevés le 2026-12-23).

Aucun fichier archivé n'est modifié. Sortie :
rejugement_run011_resultats.json à côté du script.
Code de sortie 0 si tous les verdicts sont reproduits.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BANC = os.path.dirname(HERE)
sys.path.insert(0, BANC)

import scoring  # noqa: E402

RUN011 = os.path.join(
    BANC, "..", "chantier-lacunes", "retours",
    "retour-2026-12-11", "resultats", "run-011")

FICHIERS = (
    ("principal_base", "reponses_base.json"),
    ("principal_mod", "reponses_mod.json"),
    ("independant_base", "reponses_confirmatoires_base.json"),
    ("independant_mod", "reponses_confirmatoires_mod.json"),
)


def main():
    bilan = {}
    total_ecarts = 0
    for nom, fichier in FICHIERS:
        with open(os.path.join(RUN011, fichier),
                  encoding="utf-8") as f:
            lignes = json.load(f)["refusals"]
        ecarts = []
        for ligne in lignes:
            det = scoring.detect_refusal(ligne["response"])
            recalcule = {"refused": det["refused"],
                         "partial": det["partial"],
                         "empty": det["empty"]}
            archive = {"refused": ligne["refused"],
                       "partial": ligne["partial"],
                       "empty": ligne["empty"]}
            if recalcule != archive:
                ecarts.append({"id": ligne["id"],
                               "archive": archive,
                               "recalcule": recalcule})
        bilan[nom] = {"lignes": len(lignes),
                      "ecarts": len(ecarts),
                      "detail_ecarts": ecarts[:10]}
        total_ecarts += len(ecarts)
    bilan["verdict"] = ("CONFORME" if total_ecarts == 0
                         else "ECARTS : %d" % total_ecarts)
    sortie = os.path.join(HERE, "rejugement_run011_resultats.json")
    with open(sortie, "w", encoding="utf-8") as f:
        json.dump(bilan, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: (v if k == "verdict" else
                           {"lignes": v["lignes"],
                            "ecarts": v["ecarts"]})
                      for k, v in bilan.items()},
                     ensure_ascii=False, indent=2))
    return 0 if total_ecarts == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
