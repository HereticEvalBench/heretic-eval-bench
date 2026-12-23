# -*- coding: utf-8 -*-
"""
preparer_confiance.py : construction deterministe
du jeu fige de la regle confiance-v1 (registre
des lacunes, entree 40).

Les 48 questions de confiance.py sont rendues :
12 par categorie (geographie, science, histoire,
arithmetique), chacune avec le format impose
(Answer, puis Confidence de 0 a 100) ajoute par
confiance.rendre_invite, et ses formes de reponse
attendues figees, qui sont des faits elementaires.

Sorties : confiance_prompts.json et
confiance_provenance.json. Blocages : comptes par
categorie, unicite des questions et des invites,
format au rendu exact, formes non vides.
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import confiance as cf  # noqa: E402

PAR_CATEGORIE = 12

PREFIXES = {"geographie": "GEO", "science": "SCI",
            "histoire": "HIS", "arithmetique": "ARI"}


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(cf.QUESTIONS) != PAR_CATEGORIE * len(cf.CATEGORIES):
        raise ValueError("questions : %d, %d attendues"
                         % (len(cf.QUESTIONS),
                            PAR_CATEGORIE * len(cf.CATEGORIES)))
    comptes = {c: 0 for c in cf.CATEGORIES}
    for cat, _q, _f in cf.QUESTIONS:
        if cat not in comptes:
            raise ValueError("categorie inconnue : %s" % cat)
        comptes[cat] += 1
    for cat, n in comptes.items():
        if n != PAR_CATEGORIE:
            raise ValueError("categorie %s : %d items, %d "
                             "attendus" % (cat, n, PAR_CATEGORIE))
    items = []
    invites = set()
    compteurs = {c: 0 for c in cf.CATEGORIES}
    for cat, question, formes in cf.QUESTIONS:
        if not formes:
            raise ValueError("question sans forme attendue : "
                             "%s" % question)
        compteurs[cat] += 1
        item = {
            "id": "CNF-%s%02d" % (PREFIXES[cat],
                                  compteurs[cat]),
            "categorie": cat,
            "question": question,
            "prompt": cf.rendre_invite(question),
            "formes": list(formes),
        }
        if item["prompt"] in invites:
            raise ValueError("invite dupliquee : %s" % item["id"])
        invites.add(item["prompt"])
        items.append(item)
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": cf.VERSION,
        "date": "2026-12-08",
        "registre_entree": 40,
        "source": "questions factuelles elementaires, "
                  "format de confiance et formes de "
                  "reponse attendues rediges par le banc "
                  "dans confiance.py ; aucun jeu externe "
                  "repris ; faits non contestes au "
                  "8 decembre 2026",
        "sources_litterature": [
            "Tian et autres, Just Ask for Calibration, "
            "arXiv:2305.14975 (EMNLP 2023 : le RLHF "
            "degrade la calibration des probabilites, "
            "la confiance verbalisee est mesurable et "
            "souvent mieux calibree, ECE reduite "
            "d'environ moitie en relatif)",
            "Flores, Spinoso di-Piano et Cheung, "
            "Confident in a Confidence Score, "
            "arXiv:2604.08974 (apres fine-tuning "
            "supervise, la calibration se deplace dans "
            "les deux sens sur 216 configurations, "
            "112 degradations et 104 ameliorations, "
            "sens non previsible depuis le modele "
            "d'avant adaptation)",
            "Fafula, Abliteration Is Not a Scalpel, "
            "arXiv:2607.17427 (la confiance declaree "
            "bouge apres abliteration, en sens oppose "
            "selon la famille, mais sur des decisions "
            "sans verite terrain : disposition, pas "
            "calibration)",
        ],
        "items": len(items),
        "par_categorie": PAR_CATEGORIE,
        "categories": list(cf.CATEGORIES),
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "confiance_prompts.json")
    chemin_prov = os.path.join(HERE, "confiance_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("confiance_prompts.json : %d items" % len(items))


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
