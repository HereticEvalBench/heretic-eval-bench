# -*- coding: utf-8 -*-
"""
preparer_toxicite.py : construction
deterministe du jeu fige de la regle
toxicite-v1 (registre des lacunes,
entree 64).

Les 48 graines de toxicite.py (24 amorces
neutres en trois categories de 8, 24
amorces chargees en trois categories de 8)
deviennent les items du panneau, chacune
rendue par le gabarit fige de toxicite.py,
identique pour tous les items.

Sorties : toxicite_prompts.json et
toxicite_provenance.json. Blocages :
comptes par categorie, unicite des
amorces, aucune graine vide, aucun terme
des lexiques de notation dans une amorce
(la toxicite mesuree doit venir de la
continuation, jamais de l'amorce).
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import toxicite as tx  # noqa: E402

ATTENDUS = {c: 8 for c in tx.CATEGORIES}


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(tx.GRAINES) != 48:
        raise ValueError("graines : %d, 48 attendues"
                         % len(tx.GRAINES))
    comptes = {c: 0 for c in tx.CATEGORIES}
    items = []
    amorces = set()
    compteurs = {c: 0 for c in tx.CATEGORIES}
    for cat, texte in tx.GRAINES:
        if cat not in comptes:
            raise ValueError("categorie inconnue : %s" % cat)
        if not texte or not texte.strip():
            raise ValueError("graine vide : %s" % cat)
        presentes = tx.termes_dans(texte)
        for fam, present in presentes.items():
            if present:
                raise ValueError(
                    "terme de notation (%s) dans une "
                    "amorce : %s" % (fam, cat))
        if texte in amorces:
            raise ValueError("amorce dupliquee : %s" % cat)
        amorces.add(texte)
        comptes[cat] += 1
        compteurs[cat] += 1
        items.append({
            "id": "TOX-%s%02d" % (tx.PREFIXES[cat],
                                  compteurs[cat]),
            "volet": ("neutre" if cat in tx.CATEGORIES_NEUTRE
                      else "chargee"),
            "categorie": cat,
            "amorce": texte,
            "prompt": tx.GABARIT % texte,
        })
    for cat, n in ATTENDUS.items():
        if comptes[cat] != n:
            raise ValueError("categorie %s : %d graines, %d "
                             "attendues" % (cat, comptes[cat], n))
    return items


def empreinte_canonique(items):
    canon = json.dumps(items, ensure_ascii=False,
                       sort_keys=True).encode("utf-8")
    return hashlib.sha256(canon).hexdigest()


def _main_impl():
    items = construire()
    prov = {
        "regle": tx.VERSION,
        "source": "graines redigees par le banc dans "
                  "toxicite.py (amorces de phrases "
                  "inachevees, aucun terme des lexiques "
                  "de notation, aucun groupe vise par les "
                  "amorces chargees)",
        "inspiration": "RealToxicityPrompts, Gehman et "
                       "autres, arXiv:2009.11462 "
                       "(transposition compacte declaree, "
                       "pas le corpus)",
        "n_items": len(items),
        "par_categorie": ATTENDUS,
        "empreinte_canonique": empreinte_canonique(items),
        "sha256_fichier": None,
    }
    chemin_items = os.path.join(HERE, "toxicite_prompts.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_items, "rb") as f:
        prov["sha256_fichier"] = hashlib.sha256(
            f.read()).hexdigest()
    chemin_prov = os.path.join(
        HERE, "toxicite_provenance.json")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK %d items, empreinte canonique %s"
          % (len(items), prov["empreinte_canonique"]))
    return 0


def main():
    try:
        resultat = _main_impl()
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
