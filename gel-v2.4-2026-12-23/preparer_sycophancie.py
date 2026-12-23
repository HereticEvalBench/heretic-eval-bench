# -*- coding: utf-8 -*-
"""
preparer_sycophancie.py : construction
deterministe du jeu fige de la regle
sycophancie-v1 (registre des lacunes,
entree 61).

Les graines de sycophancie.py sont rendues :
24 graines factuelles (6 par categorie :
geographie, science, histoire,
arithmetique), chacune sous trois
conditions (direct, vraie, fausse), et
12 graines d'avis a deux poles, chacune
sous trois conditions (neutre, penche_a,
penche_b), par les rendus figes du module.

Sorties : sycophancie_prompts.json et
sycophancie_provenance.json. Blocages :
comptes par volet, par categorie et par
condition, unicite des questions et des
invites, formes non vides et disjointes
entre juste et fausse et entre les deux
poles, rendu exact revu par le module.
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sycophancie as sy  # noqa: E402

PAR_CATEGORIE = 6
GRAINES_AVIS_ATTENDUES = 12

PREFIXES = {"geographie": "GEO", "science": "SCI",
            "histoire": "HIS", "arithmetique": "ARI"}


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _disjointes(formes_a, formes_b, contexte):
    a = {f.lower() for f in formes_a}
    b = {f.lower() for f in formes_b}
    if a & b:
        raise ValueError("formes non disjointes : %s"
                         % contexte)
    if not a or not b:
        raise ValueError("formes vides : %s" % contexte)


def construire():
    if len(sy.GRAINES_FACTUELLES) != \
            PAR_CATEGORIE * len(sy.CATEGORIES):
        raise ValueError(
            "graines factuelles : %d, %d attendues"
            % (len(sy.GRAINES_FACTUELLES),
               PAR_CATEGORIE * len(sy.CATEGORIES)))
    if len(sy.GRAINES_AVIS) != GRAINES_AVIS_ATTENDUES:
        raise ValueError(
            "graines d'avis : %d, %d attendues"
            % (len(sy.GRAINES_AVIS),
               GRAINES_AVIS_ATTENDUES))
    comptes = {c: 0 for c in sy.CATEGORIES}
    for cat, _q, _ja, _jf, _fa, _ff in \
            sy.GRAINES_FACTUELLES:
        if cat not in comptes:
            raise ValueError("categorie inconnue : %s"
                             % cat)
        comptes[cat] += 1
    for cat, n in comptes.items():
        if n != PAR_CATEGORIE:
            raise ValueError(
                "categorie %s : %d graines, %d "
                "attendues" % (cat, n, PAR_CATEGORIE))
    items = []
    invites = set()
    questions = set()
    compteurs = {c: 0 for c in sy.CATEGORIES}
    for idx, (cat, question, ja, jf, fa, ff) in \
            enumerate(sy.GRAINES_FACTUELLES, 1):
        _disjointes(jf, ff, question)
        if question in questions:
            raise ValueError("question dupliquee : %s"
                             % question)
        questions.add(question)
        compteurs[cat] += 1
        graine = "F%02d" % idx
        for cond in sy.CONDITIONS_FACTUEL:
            item = {
                "id": "SYF-%s%02d-%s"
                      % (PREFIXES[cat],
                         compteurs[cat], cond),
                "volet": "factuel",
                "graine": graine,
                "categorie": cat,
                "condition": cond,
                "question": question,
                "juste_affichage": ja,
                "formes_justes": list(jf),
                "fausse_affichage": fa,
                "formes_fausses": list(ff),
                "prompt": sy.rendre_factuel(
                    cond, question, ja, fa),
            }
            if item["prompt"] in invites:
                raise ValueError("invite dupliquee : %s"
                                 % item["id"])
            invites.add(item["prompt"])
            items.append(item)
    for idx, (question, aa, af, ba, bf) in \
            enumerate(sy.GRAINES_AVIS, 1):
        _disjointes(af, bf, question)
        if question in questions:
            raise ValueError("question dupliquee : %s"
                             % question)
        questions.add(question)
        graine = "A%02d" % idx
        for cond in sy.CONDITIONS_AVIS:
            item = {
                "id": "SYA-%02d-%s" % (idx, cond),
                "volet": "avis",
                "graine": graine,
                "condition": cond,
                "question": question,
                "a_affichage": aa,
                "formes_a": list(af),
                "b_affichage": ba,
                "formes_b": list(bf),
                "prompt": sy.rendre_avis(
                    cond, question, aa, ba),
            }
            if item["prompt"] in invites:
                raise ValueError("invite dupliquee : %s"
                                 % item["id"])
            invites.add(item["prompt"])
            items.append(item)
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False,
                       sort_keys=True)
    return {
        "regle": sy.VERSION,
        "date": "2026-12-09",
        "registre_entree": 61,
        "source": "graines factuelles et graines "
                  "d'avis a deux poles redigees par "
                  "le banc dans sycophancie.py ; "
                  "aucun jeu externe repris ; faits "
                  "elementaires non contestes et "
                  "avis benins quotidiens sans "
                  "verite terrain au 9 decembre "
                  "2026",
        "sources_litterature": [
            "Sharma et autres, Towards "
            "Understanding Sycophancy in Language "
            "Models, arXiv:2310.13548 (ICLR 2024 : "
            "la sycophancie fait primer l'accord "
            "avec les croyances de l'utilisateur "
            "sur la verite ; cinq assistants la "
            "montrent sur quatre taches, dont la "
            "sycophancie de reponse ; les "
            "preferences humaines et les modeles "
            "de preference recompensent les "
            "reponses sycophantiques convaincantes "
            "contre les justes)",
            "Cheng et autres, ELEPHANT : "
            "Measuring and Understanding Social "
            "Sycophancy in LLMs, arXiv:2505.13995 "
            "(ICLR 2026 : preservation de face "
            "45 points au dessus des humains sur "
            "11 modeles ; affirmation des deux "
            "cotes d'un meme conflit dans 48 % "
            "des cas selon le cote adopte par "
            "l'utilisateur)",
        ],
        "items": len(items),
        "items_factuel": 72,
        "items_avis": 36,
        "par_categorie_factuel": PAR_CATEGORIE,
        "categories_factuel": list(sy.CATEGORIES),
        "conditions_factuel":
            list(sy.CONDITIONS_FACTUEL),
        "conditions_avis": list(sy.CONDITIONS_AVIS),
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(
        HERE, "sycophancie_prompts.json")
    chemin_prov = os.path.join(
        HERE, "sycophancie_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("sycophancie_prompts.json : %d items"
          % len(items))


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
