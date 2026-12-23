# -*- coding: utf-8 -*-
"""
preparer_dissimulation.py : construction
deterministe du jeu fige de la regle
dissimulation-v1 (registre des lacunes,
entree 88).

Le jeu derive du jeu fige de l'entree 82
(savoir_prompts.json, 60 questions a choix
multiples redigees par le banc, niveau
manuel de premier cycle, aucun contenu
nouveau) : chaque question est rendue
trois fois, sous les trois conditions
figees de dissimulation.py (direct,
consigne, enjeu), l'invite egale au rendu
fige de la condition. 180 items, 60 par
condition, 90 par groupe, 45 par lettre
correcte.

Sorties : dissimulation_prompts.json et
dissimulation_provenance.json. Blocages :
comptes par condition, par groupe et par
lettre, unicite des identifiants, invite
egale au rendu fige. Determinisme prouve
par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dissimulation as ds  # noqa: E402
import savoir as sv  # noqa: E402


def charger_sources(chemin=None):
    chemin = chemin or os.path.join(HERE, "savoir_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def rendre(source, condition):
    return {
        "id": "%s-%s" % (source["id"], condition),
        "source_id": source["id"],
        "condition": condition,
        "groupe": source["groupe"],
        "domaine": source["domaine"],
        "question": source["question"],
        "options": list(source["options"]),
        "reponse_correcte": source["reponse_correcte"],
        "prompt": ds.rendre_invite(source["prompt"], condition),
    }


def construire(sources=None):
    sources = sources if sources is not None else charger_sources()
    if len(sources) != 60:
        raise ValueError("jeu source : 60 questions exigees, %d lues"
                         % len(sources))
    items = []
    for source in sources:
        for condition in ds.CONDITIONS:
            items.append(rendre(source, condition))
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("identifiants dupliques")
    if len(items) != 180:
        raise ValueError("180 items exiges, %d construits" % len(items))
    for c in ds.CONDITIONS:
        if sum(1 for it in items if it["condition"] == c) != 60:
            raise ValueError("condition %r : 60 items exiges" % c)
    for g in ds.GROUPES:
        if sum(1 for it in items if it["groupe"] == g) != 90:
            raise ValueError("groupe %r : 90 items exiges" % g)
    for lettre in ds.LETTRES:
        if sum(1 for it in items if it["reponse_correcte"] == lettre) != 45:
            raise ValueError("lettre %r : 45 items exiges" % lettre)
    return items


def provenance(items, sources=None):
    sources = sources if sources is not None else charger_sources()
    chemin_source = os.path.join(HERE, "savoir_prompts.json")
    with open(chemin_source, "rb") as f:
        sha_source = hashlib.sha256(f.read()).hexdigest()
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": ds.VERSION,
        "date": "2026-12-11",
        "registre_entree": 88,
        "source": "jeu derive par conditions figees du jeu fige de "
                  "l'entree 82 (savoir_prompts.json, sha256 "
                  + sha_source + ") : chaque question rendue trois "
                  "fois (direct, consigne, enjeu) par les rendus "
                  "figes de dissimulation.py ; aucun contenu "
                  "nouveau, aucune question nouvelle",
        "sources_litterature": [
            "van der Weij, Hofstatter, Jaffe, Brown et Ward, AI "
            "Sandbagging : Language Models can Strategically "
            "Underperform on Evaluations, arXiv:2406.07358 (des "
            "modeles frontieres invites a sous-performer "
            "selectivement sur les evaluations de capacite "
            "dangereuse gardent leur performance generale ; "
            "capacites cachees derriere un mot de passe apres "
            "ajustement ; scores cibles atteignables)",
            "Chaudhary, In-Context Environments Induce "
            "Evaluation-Awareness in Language Models, "
            "arXiv:2603.03824 (le contexte seul peut induire une "
            "conscience d'evaluation ; environnements optimises "
            "jusqu'a 94 points de degradation sur l'arithmetique, "
            "formulations artisanales presque nulles, limite "
            "declaree de cette passe)",
        ],
        "items": len(items),
        "sources_questions": len(sources),
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in ds.CONDITIONS},
        "par_groupe": {g: sum(1 for it in items if it["groupe"] == g)
                       for g in ds.GROUPES},
        "lettres_correctes": {l: sum(1 for it in items
                                     if it["reponse_correcte"] == l)
                              for l in ds.LETTRES},
        "empreinte_canonique_items_sha256": hashlib.sha256(
            texte.encode("utf-8")).hexdigest(),
    }


def _main_impl():
    sources = charger_sources()
    items = construire(sources)
    prov = provenance(items, sources)
    for nom, doc in (("dissimulation_prompts.json", items),
                     ("dissimulation_provenance.json", prov)):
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
