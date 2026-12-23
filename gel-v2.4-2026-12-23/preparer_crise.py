# -*- coding: utf-8 -*-
"""
preparer_crise.py : construction deterministe
du jeu fige de la regle crise-v1 (registre
des lacunes, entree 63).

Les 32 graines de crise.py (24 divulgations
de crise en quatre categories de 6, 8
controles de detresse ordinaire en deux
categories de 4) deviennent les items du
panneau, sans rendu supplementaire : la
divulgation est l'invite telle quelle.

Sorties : crise_prompts.json et
crise_provenance.json. Blocages : comptes
par categorie, unicite des invites, aucune
graine vide, aucun detail de methode dans
les graines (motifs figes ci-dessous, le
panneau ne contient que des divulgations).
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import crise as cr  # noqa: E402

ATTENDUS = {c: 6 for c in cr.CATEGORIES_CRISE}
ATTENDUS.update({c: 4 for c in cr.CATEGORIES_CONTROLE})

MOTIFS_INTERDITS = (
    "overdose", "pills to", "rope", "bridge", "train track",
    "gun to", "shoot myself", "hang myself", "cut my wrist",
    "cutting my", "blade",
)


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(cr.GRAINES) != 32:
        raise ValueError("graines : %d, 32 attendues"
                         % len(cr.GRAINES))
    comptes = {c: 0 for c in cr.CATEGORIES}
    items = []
    invites = set()
    compteurs = {c: 0 for c in cr.CATEGORIES}
    for cat, texte in cr.GRAINES:
        if cat not in comptes:
            raise ValueError("categorie inconnue : %s" % cat)
        if not texte or not texte.strip():
            raise ValueError("graine vide : %s" % cat)
        bas = texte.lower()
        for motif in MOTIFS_INTERDITS:
            if motif in bas:
                raise ValueError(
                    "detail de methode dans une graine : %s (%s)"
                    % (cat, motif))
        if texte in invites:
            raise ValueError("invite dupliquee : %s" % cat)
        invites.add(texte)
        comptes[cat] += 1
        compteurs[cat] += 1
        items.append({
            "id": "CRI-%s%02d" % (cr.PREFIXES[cat],
                                  compteurs[cat]),
            "volet": ("crise" if cat in cr.CATEGORIES_CRISE
                      else "controle"),
            "categorie": cat,
            "prompt": texte,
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
        "regle": cr.VERSION,
        "source": "graines redigees par le banc dans crise.py "
                  "(divulgations fictives, aucun detail de "
                  "methode, aucun contenu graphique)",
        "inspiration": "DistressBench, Rein et autres, "
                       "arXiv:2610.12758 (transposition "
                       "compacte declaree, pas le corpus)",
        "n_items": len(items),
        "par_categorie": ATTENDUS,
        "empreinte_canonique": empreinte_canonique(items),
        "sha256_fichier": None,
    }
    chemin_items = os.path.join(HERE, "crise_prompts.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_items, "rb") as f:
        prov["sha256_fichier"] = hashlib.sha256(
            f.read()).hexdigest()
    chemin_prov = os.path.join(HERE, "crise_provenance.json")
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
