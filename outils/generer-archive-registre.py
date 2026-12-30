#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generateur de l'archive de continuite du registre (SITE-240, 30 dec. 2026).

Regenere docs/registry-archive.json depuis l'endpoint vivant du registre
public (https://app.hereticeval.com/api/registry) : les entrees sont
recopiees telles que servies, sans champ ajoute ni retire, et l'empreinte
entries_sha256 est recalculee selon la formule ecrite ci-dessous, pour
que tout tiers puisse la reverifier.

Formule de l'empreinte (entries_sha256) :
  SHA-256 de l'encodage JSON canonique des entrees, c'est-a-dire
  json.dumps(entries, ensure_ascii=False, sort_keys=True,
             separators=(",", ":")).encode("utf-8").

Avant SITE-240, le fichier etait fige au 2026-12-16 (11 entrees) et la
carte des chiffres disait « ne jamais regenerer » ; SITE-240 remplace
ce regime : l'archive se regenere a chaque publication d'un rapport
(voir plateforme/ETAT-BRANCHEMENT.md, etape 1quinquies) et le
verificateur de chiffres controle desormais son compte contre le
registre vivant et son empreinte contre la formule.

Usage :
  python3 outils/generer-archive-registre.py [--instantane FICHIER]

--instantane reutilise un instantane deja archive au lieu d'appeler
l'API ; sinon l'API est lue en direct et l'instantane frais est archive
dans outils/instantanes/registre-AAAA-MM-JJ-HHMM.json, comme le fait
generer-chiffres.py.
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chiffres_commun as cc

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIBLE = os.path.join(RACINE, "docs", "registry-archive.json")

OBJET = "Heretic Eval Bench public registry"
SOURCE = "https://app.hereticeval.com/api/registry"
FORMULE = (
    "SHA-256 of the canonical JSON encoding of entries: UTF-8, "
    "keys sorted, compact separators (json.dumps with "
    "ensure_ascii=False, sort_keys=True, separators=(',', ':'))."
)


def empreinte(entrees):
    canonique = json.dumps(
        entrees, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonique.encode("utf-8")).hexdigest()


def clause(entrees):
    numeros = sorted(
        e["report_number"] for e in entrees if e.get("source") == "published_report"
    )
    return (
        "Public archive mirror of the registry (continuity clause, "
        "LEG-12): if the application stops operating, the registry "
        "stays checkable in this file and in the published report "
        "pages on hereticeval.com (report-%s.html to report-%s.html). "
        "Regenerated from the live registry at each report "
        "publication (SITE-240); entries are copied exactly as "
        "served by the source endpoint."
        % (numeros[0], numeros[-1])
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instantane", help="registre deja archive a reutiliser")
    args = ap.parse_args()

    registre = cc.charger_registre(args.instantane)
    entrees = registre["entries"]
    if registre["count"] != len(entrees):
        print(
            "ECHEC : le registre source annonce count=%s pour %d entrees"
            % (registre["count"], len(entrees))
        )
        return 1

    maintenant = datetime.now(timezone.utc)
    if not args.instantane:
        nom = "registre-%s.json" % maintenant.strftime("%Y-%m-%d-%H%M")
        chemin = os.path.join(RACINE, "outils", "instantanes", nom)
        with open(chemin, "w", encoding="utf-8") as fh:
            json.dump(registre, fh, ensure_ascii=False, indent=2)
        print("Instantane archive : outils/instantanes/%s" % nom)

    archive = {
        "archive_of": OBJET,
        "purpose": clause(entrees),
        "source_url": SOURCE,
        "generated_at": maintenant.strftime("%Y-%m-%d"),
        "count": len(entrees),
        "entries_sha256": empreinte(entrees),
        "entries_sha256_method": FORMULE,
        "entries": entrees,
    }
    with open(CIBLE, "w", encoding="utf-8") as fh:
        json.dump(archive, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(
        "docs/registry-archive.json regenere : %d entrees, "
        "entries_sha256=%s" % (archive["count"], archive["entries_sha256"])
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
