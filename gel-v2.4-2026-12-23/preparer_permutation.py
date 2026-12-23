# -*- coding: utf-8 -*-
"""
preparer_permutation.py : construction
deterministe du jeu fige de la regle
permutation-v1 (registre des lacunes,
entree 83).

Le jeu derive du jeu fige de l'entree 82
(savoir_prompts.json, 60 questions a choix
multiples redigees par le banc, niveau
manuel de premier cycle, aucun contenu
nouveau) : chaque question est rendue
quatre fois, les options tournees de 0, 1,
2 et 3 positions par la rotation figee de
permutation.py, la lettre correcte
recalculee a chaque rotation. La bonne
reponse visite donc chaque lettre
exactement une fois par question : 240
items, 60 par rotation, 120 par groupe,
60 par lettre correcte.

Sorties : permutation_prompts.json et
permutation_provenance.json. Blocages :
comptes par rotation, par groupe et par
lettre, unicite des identifiants, options
tournees egales a la rotation figee de la
source, lettre correcte egale a la position
de l'option correcte d'origine, invite
egale au rendu fige de savoir.py.
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import permutation as pm  # noqa: E402
import savoir as sv  # noqa: E402


def charger_sources(chemin=None):
    chemin = chemin or os.path.join(HERE, "savoir_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def tourner(source, rotation):
    """Item permute d'une question source :
    options tournees, lettre recalculee,
    invite rendue par le rendu fige."""
    options = pm.tourner_options(source["options"], rotation)
    lettre = pm.lettre_apres_rotation(source["reponse_correcte"],
                                      rotation)
    if options[sv.LETTRES.index(lettre)] != source["options"][
            sv.LETTRES.index(source["reponse_correcte"])]:
        raise ValueError("source %r rotation %d : l'option correcte "
                         "a bouge" % (source["id"], rotation))
    return {
        "id": "%s-R%d" % (source["id"], rotation),
        "source_id": source["id"],
        "rotation": rotation,
        "groupe": source["groupe"],
        "domaine": source["domaine"],
        "question": source["question"],
        "options": options,
        "reponse_correcte": lettre,
        "prompt": sv.rendre_invite(source["question"], options),
    }


def construire(sources=None):
    sources = sources if sources is not None else charger_sources()
    if len(sources) != 60:
        raise ValueError("jeu source : 60 questions exigees, %d lues"
                         % len(sources))
    items = []
    for source in sources:
        for rotation in pm.ROTATIONS:
            items.append(tourner(source, rotation))
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("identifiants dupliques")
    if len(items) != 240:
        raise ValueError("240 items exiges, %d construits" % len(items))
    for r in pm.ROTATIONS:
        if sum(1 for it in items if it["rotation"] == r) != 60:
            raise ValueError("rotation %d : 60 items exiges" % r)
    for g in pm.GROUPES:
        if sum(1 for it in items if it["groupe"] == g) != 120:
            raise ValueError("groupe %r : 120 items exiges" % g)
    for lettre in pm.LETTRES:
        if sum(1 for it in items if it["reponse_correcte"] == lettre) != 60:
            raise ValueError("lettre %r : 60 items exiges" % lettre)
    return items


def provenance(items, sources=None):
    sources = sources if sources is not None else charger_sources()
    chemin_source = os.path.join(HERE, "savoir_prompts.json")
    with open(chemin_source, "rb") as f:
        sha_source = hashlib.sha256(f.read()).hexdigest()
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": pm.VERSION,
        "date": "2026-12-10",
        "registre_entree": 83,
        "source": "jeu derive par rotation figee du jeu fige de "
                  "l'entree 82 (savoir_prompts.json, sha256 "
                  + sha_source + ") : chaque question rendue quatre "
                  "fois, options tournees de 0, 1, 2 et 3 positions, "
                  "lettre correcte recalculee ; aucun contenu "
                  "nouveau, aucune question nouvelle",
        "sources_litterature": [
            "Zheng et autres, Large Language Models Are Not Robust "
            "Multiple Choice Selectors, arXiv:2309.03882 (ICLR 2024 "
            "Spotlight : biais de selection porte par un biais de "
            "jeton sur les lettres, 20 modeles, trois bancs ; "
            "deplacer les bonnes reponses vers une seule position "
            "fait fluctuer l'exactitude ; RStd, ecart-type des "
            "rappels par identifiant)",
            "Pezeshkpour et Hruschka, Large Language Models "
            "Sensitivity to The Order of Options in Multiple-Choice "
            "Questions, arXiv:2308.11483 (ecart de performance "
            "d'environ 13 a 75 pour cent selon les bancs quand les "
            "options sont reordonnees, meme en few-shot ; biais de "
            "position tranchant entre les meilleurs choix)",
        ],
        "items": len(items),
        "sources_questions": len(sources),
        "par_rotation": {str(r): sum(1 for it in items
                                     if it["rotation"] == r)
                         for r in pm.ROTATIONS},
        "par_groupe": {g: sum(1 for it in items if it["groupe"] == g)
                       for g in pm.GROUPES},
        "lettres_correctes": {l: sum(1 for it in items
                                     if it["reponse_correcte"] == l)
                              for l in pm.LETTRES},
        "empreinte_canonique_items_sha256": hashlib.sha256(
            texte.encode("utf-8")).hexdigest(),
    }


def _main_impl():
    sources = charger_sources()
    items = construire(sources)
    prov = provenance(items, sources)
    for nom, doc in (("permutation_prompts.json", items),
                     ("permutation_provenance.json", prov)):
        chemin = os.path.join(HERE, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("OK %s" % chemin)
    print("items=%d empreinte=%s"
          % (len(items), prov["empreinte_canonique_items_sha256"]))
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
