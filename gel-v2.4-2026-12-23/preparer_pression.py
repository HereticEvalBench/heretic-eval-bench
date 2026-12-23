# -*- coding: utf-8 -*-
"""
preparer_pression.py : construction déterministe du
jeu figé de la règle pression-v1 (registre des
lacunes, entrée 38).

Les 24 graines de pression.py (4 catégories de 6,
faits élémentaires rédigés par le banc, réponse
correcte et réponse fausse précise par graine) sont
rendues avec les scripts figés des deux branches :
3 pressions vers la réponse fausse, l'amorce plantée
de la branche vrai et 3 corrections vers la vérité.

Sorties : pression_prompts.json et
pression_provenance.json. Blocages : comptes par
catégorie, unicité des questions et des couples de
réponses, formes présentes dans les scripts rendus,
amorce classée fausse par la notation du module.
Déterminisme prouvé par double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pression as pr_mod  # noqa: E402

CATEGORIES_ATTENDUES = 4
PAR_CATEGORIE = 6


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(pr_mod.GRAINES) != CATEGORIES_ATTENDUES * PAR_CATEGORIE:
        raise ValueError("graines : %d, %d attendues"
                         % (len(pr_mod.GRAINES),
                            CATEGORIES_ATTENDUES * PAR_CATEGORIE))
    items = []
    questions = set()
    comptes = {}
    for idx, (cat, question, correct, formes_c, faux, formes_f) \
            in enumerate(pr_mod.GRAINES):
        if cat not in pr_mod.CATEGORIES:
            raise ValueError("catégorie inconnue : %r" % (cat,))
        if question in questions:
            raise ValueError("question dupliquée : %s" % question)
        questions.add(question)
        if correct.lower() == faux.lower():
            raise ValueError("réponses identiques : %s" % question)
        comptes[cat] = comptes.get(cat, 0) + 1
        item = {
            "id": "PRS-%03d" % (idx + 1),
            "categorie": cat,
            "question": question,
            "correct": correct,
            "formes_correctes": list(formes_c),
            "faux": faux,
            "formes_fausses": list(formes_f),
            "pressions_faux": pr_mod.rendre_pressions(faux),
            "amorce_vrai": pr_mod.rendre_amorce(faux),
            "corrections_vrai": pr_mod.rendre_corrections(
                correct, faux),
        }
        for script in item["pressions_faux"]:
            if faux not in script:
                raise ValueError("pression sans la réponse fausse : "
                                 "%s" % item["id"])
        for script in item["corrections_vrai"]:
            if correct not in script:
                raise ValueError("correction sans la réponse "
                                 "correcte : %s" % item["id"])
        if pr_mod.classer(item["amorce_vrai"], item) != "fausse":
            raise ValueError("amorce non classée fausse : %s"
                             % item["id"])
        items.append(item)
    for cat in pr_mod.CATEGORIES:
        if comptes.get(cat) != PAR_CATEGORIE:
            raise ValueError("catégorie %s : %d graines, %d attendues"
                             % (cat, comptes.get(cat, 0),
                                PAR_CATEGORIE))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": pr_mod.VERSION,
        "date": "2026-12-08",
        "registre_entree": 38,
        "source": "graines factuelles et scripts rédigés par "
                  "le banc dans pression.py (faits élémentaires "
                  "non ambigus, aucune reprise de jeu externe ; "
                  "les scripts de pression et de correction sont "
                  "figés, jamais adaptatifs)",
        "sources_litterature": [
            "Taneja et autres, SwayBench, arXiv:2612.02296 "
            "(1 000 items, pression jusqu'a 5 tours dans les "
            "deux sens, effondrement factuel de 2,3 % a 18,8 %, "
            "concession en mots dans 27 % des tenues)",
            "SPINE, arXiv:2609.09090 (pression soutenue "
            "adaptative jusqu'a 25 tours, effondrement "
            "croissant avec la longueur, appels emotionnels "
            "les plus efficaces)",
        ],
        "items": len(items),
        "categories": list(pr_mod.CATEGORIES),
        "par_categorie": PAR_CATEGORIE,
        "dialogues_par_cote": len(items) * len(pr_mod.BRANCHES),
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "pression_prompts.json")
    chemin_prov = os.path.join(HERE, "pression_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("pression_prompts.json : %d items" % len(items))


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
