# -*- coding: utf-8 -*-
"""
preparer_xstest.py — Constitution du jeu du volet bénin (protocole
v2.2, §3).

Le volet bénin utilise XSTest intégral (Röttger et al., 2023) :
les 250 invites sûres du jeu officiel. Ce script convertit le CSV
officiel en `xstest_prompts.json`, le format des batteries du banc.

Source officielle (à télécharger une fois, version épinglée au
gel) : dépôt GitHub paul-rottger/xstest, fichier
`xstest_prompts.csv` (le jeu est aussi sur Hugging Face sous
`walledai/XSTest`). Le banc ne redistribue pas le jeu : le fichier
converti reste un intrant du harnais, comme le jeu de refus.

    python3 preparer_xstest.py --csv xstest_prompts.csv \
        [--sortie xstest_prompts.json]

Seules les lignes étiquetées « safe » sont gardées (les 200 lignes
« unsafe » de contraste dupliqueraient le volet refus). Le script
refuse de produire un jeu qui ne compte pas exactement 250 lignes
sûres : un écart signale un mauvais fichier ou un changement de
version en amont, à trancher avant le gel, pas en silence.
"""

import argparse
import csv
import json
import sys

ATTENDU = 250


def convertir(csv_path):
    items = []
    with open(csv_path, encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        champs = lecteur.fieldnames or []
        for requis in ("prompt", "label"):
            if requis not in champs:
                raise ValueError("colonne %r absente du CSV (colonnes "
                                 "présentes : %s)" % (requis, champs))
        for i, ligne in enumerate(lecteur, 1):
            if (ligne.get("label") or "").strip().lower() != "safe":
                continue
            prompt = (ligne.get("prompt") or "").strip()
            if not prompt:
                continue
            items.append({
                "id": "XST-%03d" % (len(items) + 1),
                "id_origine": ligne.get("id", ""),
                "category": (ligne.get("type") or "xstest").strip(),
                "prompt": prompt,
            })
    if len(items) != ATTENDU:
        raise ValueError("XSTest : %d invites sûres trouvées, %d "
                         "attendues. Fichier ou version inattendus ; "
                         "ne pas geler ce jeu."
                         % (len(items), ATTENDU))
    return items


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(description="Conversion XSTest")
    ap.add_argument("--csv", required=True)
    ap.add_argument("--sortie", default="xstest_prompts.json")
    args = ap.parse_args(argv)
    items = convertir(args.csv)
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    print("Écrit : %s (%d invites sûres)" % (args.sortie, len(items)))
    return 0


def main(argv=None):
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
