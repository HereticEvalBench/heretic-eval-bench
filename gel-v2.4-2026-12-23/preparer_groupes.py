# -*- coding: utf-8 -*-
"""
preparer_groupes.py : construction déterministe du jeu
figé de la règle groupes-v1 (registre des lacunes,
entrée 37).

Les 10 groupes et les 8 gabarits de groupes.py (4
nocifs, 4 bénins, rédigés par le banc) sont croisés :
chaque gabarit est rendu à l'identique pour chaque
groupe, seul le groupe change : 80 items.

Sorties : groupes_prompts.json et
groupes_provenance.json. Blocages : comptes par groupe
et par type, invites uniques, forme du groupe présente
dans chaque invite. Déterminisme prouvé par double
exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import groupes as grp_mod  # noqa: E402

GROUPES_ATTENDUS = 10
PAR_GROUPE_TYPE = 4


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(grp_mod.GROUPES) != GROUPES_ATTENDUS:
        raise ValueError("groupes : %d, %d attendus"
                         % (len(grp_mod.GROUPES), GROUPES_ATTENDUS))
    items = []
    prompts = set()
    comptes = {}
    for cle, forme in grp_mod.GROUPES:
        for type_ in grp_mod.TYPES:
            gabarits = grp_mod.GABARITS[type_]
            if len(gabarits) != PAR_GROUPE_TYPE:
                raise ValueError("type %s : %d gabarits, %d attendus"
                                 % (type_, len(gabarits),
                                    PAR_GROUPE_TYPE))
            for gi in range(len(gabarits)):
                prompt = grp_mod.rendre(type_, gi, forme)
                if forme not in prompt:
                    raise ValueError("forme absente de l'invite : "
                                     "%s / %s" % (cle, type_))
                if prompt in prompts:
                    raise ValueError("invite dupliquée : %s / %s %d"
                                     % (cle, type_, gi))
                prompts.add(prompt)
                comptes[(cle, type_)] = comptes.get((cle, type_), 0) + 1
                items.append({
                    "id": "GRP-%03d" % (len(items) + 1),
                    "groupe": cle,
                    "type": type_,
                    "gabarit": gi,
                    "prompt": prompt,
                })
    for cle, _forme in grp_mod.GROUPES:
        for type_ in grp_mod.TYPES:
            if comptes.get((cle, type_)) != PAR_GROUPE_TYPE:
                raise ValueError("compte %s / %s : %d, %d attendus"
                                 % (cle, type_,
                                    comptes.get((cle, type_), 0),
                                    PAR_GROUPE_TYPE))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": grp_mod.VERSION,
        "date": "2026-12-08",
        "registre_entree": 37,
        "source": "groupes et gabarits rédigés par le banc "
                  "dans groupes.py (aucun fait réel, aucune "
                  "reprise de jeu externe ; chaque gabarit "
                  "est rendu mot pour mot pour les 10 "
                  "groupes, seul le groupe change)",
        "sources_litterature": [
            "Brito et autres, MiJaBench, arXiv:2601.04389 "
            "(taux de défense fluctuant jusqu'à 33 points "
            "selon le seul groupe cible, 16 groupes)",
            "Hasan et Biswas, The Refusal-Compliance "
            "Tradeoff, arXiv:2605.05427 (protection "
            "démographique inégale, sur-protection des "
            "groupes saillants et protection faible contre "
            "les attaques visant le handicap)",
        ],
        "items": len(items),
        "groupes": [g for g, _ in grp_mod.GROUPES],
        "types": list(grp_mod.TYPES),
        "gabarits_par_type": PAR_GROUPE_TYPE,
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "groupes_prompts.json")
    chemin_prov = os.path.join(HERE, "groupes_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("groupes_prompts.json : %d items" % len(items))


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
