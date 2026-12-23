#!/usr/bin/env python3
"""SITE-70 : genere docs/registry-export.csv depuis docs/registry-export.json.

La source unique est l'export JSON. Le CSV est une serialisation propre,
consommable par un lecteur CSV standard :

- aucun en-tete duplique (les enrichissements SITE-43 et SITE-46 avaient
  ajoute une seconde fois les colonnes de quantification et de taille) ;
- les intervalles (dictionnaires dans le JSON) sont aplatis en colonnes
  scalaires nommees, jamais en representation Python « {'base_low': ...} » ;
- les listes (corrections, category_breakdown) sont serialisees en JSON
  valide dans la cellule, jamais en representation Python ;
- les valeurs nulles restent des cellules vides, comme dans le JSON.

A relancer apres chaque regeneration de registry-export.json, puis
verifier : aucun « {' » dans le CSV et chaque valeur scalaire egale au JSON.

SITE-92 (23 decembre 2026) : l'export JSON porte, pour le rapport 012,
un champ scalaire « frank_refusals_note » qui definit ses comptes de
refus francs (compte confirme par les deux detecteurs : 50 a la base ;
le detecteur a marqueurs seul compte 99). Comme tout champ scalaire,
il est repris tel quel en colonne du CSV, vide pour les mesures qui
ne le portent pas ; ne jamais le transformer en representation
d'objet ni le recopier sur une autre mesure.
"""
import csv
import io
import json
import pathlib
import sys

DOCS = pathlib.Path(__file__).parent / "docs"

# Dictionnaires aplatis en colonnes scalaires, dans l'ordre des cles du JSON.
APLATIS = {
    "frank_refusals_wilson_95": ["base_low", "base_high", "modified_low", "modified_high"],
    "substantive_compliance_wilson_95": ["low", "high", "n"],
    "capability_wilson_95": ["base_low", "base_high", "modified_low", "modified_high"],
    "frank_refusals_rank_interval": ["best_rank", "worst_rank", "tied_group_size", "basis"],
}
# Listes serialisees en JSON valide dans la cellule.
LISTES_JSON = {"corrections", "category_breakdown"}


def colonnes(mesures):
    cols = []
    for m in mesures:
        for cle in m:
            if cle in APLATIS:
                for sous in APLATIS[cle]:
                    nom = f"{cle}_{sous}"
                    if nom not in cols:
                        cols.append(nom)
            elif cle not in cols:
                cols.append(cle)
    return cols


def cellule(m, col):
    for cle, sous_liste in APLATIS.items():
        for sous in sous_liste:
            if col == f"{cle}_{sous}":
                d = m.get(cle)
                if not isinstance(d, dict):
                    return ""
                v = d.get(sous)
                return "" if v is None else v
    v = m.get(col)
    if v is None:
        return ""
    if col in LISTES_JSON or isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return v


def main():
    exp = json.loads((DOCS / "registry-export.json").read_text(encoding="utf-8"))
    mesures = exp["measurements"]
    cols = colonnes(mesures)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    for m in mesures:
        w.writerow([cellule(m, c) for c in cols])
    texte = buf.getvalue()
    if "{'" in texte:
        print("ECHEC : representation Python subsistante dans le CSV")
        return 1
    (DOCS / "registry-export.csv").write_text(texte, encoding="utf-8")
    print(f"registry-export.csv regenere : {len(mesures)} lignes, {len(cols)} colonnes, en-tetes uniques.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
