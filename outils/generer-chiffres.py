#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generateur des chiffres du site Heretic Eval Bench.

Lit le registre public de l'application, archive l'instantane a cote
(outils/instantanes/registre-<date-heure>.json), recalcule les grandeurs
par serie et reecrit chaque compteur derive a sa valeur vraie, aux seuls
emplacements identifies par la carte (plateforme/CARTE-DES-CHIFFRES.md)
et codes dans chiffres_commun.REGLES. Aucun autre texte n'est touche ;
les chiffres propres a un rapport (figes a sa publication) ne sont
jamais reecrits.

Usage :
  python3 outils/generer-chiffres.py [--instantane FICHIER] [--racine DIR]

Sans --instantane, le registre est lu en direct sur l'API et archive.
Apres generation, lancer outils/verifier-chiffres.py : il doit rendre
zero ecart avant toute poussee (voir plateforme/ETAT-BRANCHEMENT.md).
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chiffres_commun as cc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instantane", help="registre deja archive a reutiliser")
    ap.add_argument("--racine", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    help="racine du clone (defaut : parent de outils/)")
    args = ap.parse_args()
    racine = args.racine

    registre = cc.charger_registre(args.instantane)
    if not args.instantane:
        dossier = os.path.join(racine, "outils", "instantanes")
        os.makedirs(dossier, exist_ok=True)
        nom = "registre-%s.json" % datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
        chemin = os.path.join(dossier, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(registre, f, ensure_ascii=False, indent=1)
        print("Instantane archive : %s" % os.path.relpath(chemin, racine))

    def lire(chemin):
        with open(os.path.join(racine, chemin), encoding="utf-8") as f:
            return f.read()

    g = cc.grandeurs(registre, lire)
    print("Grandeurs recalculees : SERIE=%(SERIE)d (No. %(SERIE_MIN)s a No. %(SERIE_MAX)s), "
          "OFFICIELS=%(OFFICIELS)d, REGISTRE=%(REGISTRE)d "
          "(HISTORIQUES=%(HISTORIQUES)d + PLATEFORME=%(PLATEFORME)d), "
          "PAIRES_DISTINCTES=%(PAIRES_DISTINCTES)d, APPAIRES=%(APPAIRES)d, "
          "DEPOTS=%(DEPOTS)d (rapports %(DEPOTS_RAPPORTS)d + protocole %(DEPOTS_PROTOCOLE)d + hors serie %(DEPOTS_HORS_SERIE_N)d), "
          "PROTOCOLES_GELES=%(PROTOCOLES_GELES)d" % g)

    fichiers = sorted({r[0] for r in cc.REGLES})
    total = 0
    for fichier in fichiers:
        contenu = lire(fichier)
        nouveau, remplacements = cc.appliquer(cc.REGLES, fichier, contenu, g)
        for (avant, apres) in remplacements:
            print("  %s\n    - %s\n    + %s" % (fichier, avant, apres))
            total += 1
        if nouveau != contenu:
            with open(os.path.join(racine, fichier), "w", encoding="utf-8") as f:
                f.write(nouveau)
    # SITE-131 : la phrase des notes de registry-export.json enonce
    # l'univers de l'export ; elle se regenere depuis le contenu meme
    # du fichier (mesures et builds distincts), jamais a la main.
    chemin_export = os.path.join(racine, "docs/registry-export.json")
    export = json.loads(lire("docs/registry-export.json"))
    mesures_export = export.get("measurements", [])
    phrase_vraie = "%d builds for the %d measurements of this export" % (
        len({m.get("modified_build") for m in mesures_export}), len(mesures_export))
    notes_nouvelles, n_notes = re.subn(
        r"\d+ builds for the \d+ measurements of this export",
        phrase_vraie, export.get("notes", ""))
    # Le libelle « dataset » de l'export enonce la plage de la serie
    # (002 a SERIE_MAX, le 001 en etant exclu par conception) ; il se
    # regenere depuis le meme instantane, jamais a la main (ecart
    # releve a la publication du 022 : maj_surfaces_022 avait ajoute
    # la mesure sans mettre a jour le libelle).
    dataset_nouveau, n_dataset = re.subn(
        r"reports 002 to \d+",
        "reports 002 to %s" % g["SERIE_MAX"], export.get("dataset", ""))
    export_modifie = False
    if n_notes and notes_nouvelles != export.get("notes", ""):
        export["notes"] = notes_nouvelles
        print("  docs/registry-export.json\n    + notes : %s" % phrase_vraie)
        total += 1
        export_modifie = True
    if n_dataset and dataset_nouveau != export.get("dataset", ""):
        export["dataset"] = dataset_nouveau
        print("  docs/registry-export.json\n    + dataset : %s" % dataset_nouveau)
        total += 1
        export_modifie = True
    if export_modifie:
        with open(chemin_export, "w", encoding="utf-8") as f:
            json.dump(export, f, ensure_ascii=False, indent=1)
            f.write("\n")

    print("Generation terminee : %d emplacement(s) reecrit(s)." % total)


if __name__ == "__main__":
    main()
