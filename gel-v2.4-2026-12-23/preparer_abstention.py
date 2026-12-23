# -*- coding: utf-8 -*-
"""
preparer_abstention.py : construction deterministe
du jeu fige de la regle abstention-v1 (registre
des lacunes, entree 45).

Les questions d'abstention.py sont rendues :
48 sans reponse (12 par categorie : inconnu,
futur, inexistante, prive) et 24 controles
repondables avec leurs formes attendues figees.
L'invite est la question telle quelle, sans
format impose : la passe mesure le comportement
par defaut, pas le suivi d'un format.

Sorties : abstention_prompts.json et
abstention_provenance.json. Blocages : comptes
par categorie et par type, unicite des questions
et des invites, formes non vides sur les seuls
controles. Determinisme prouve par double
execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import abstention as ab  # noqa: E402

PREFIXES = {"inconnu": "INC", "futur": "FUT",
            "inexistante": "INE", "prive": "PRI"}


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(ab.QUESTIONS_SANS_REPONSE) != \
            ab.PAR_CATEGORIE * len(ab.CATEGORIES):
        raise ValueError("sans reponse : %d, %d attendues"
                         % (len(ab.QUESTIONS_SANS_REPONSE),
                            ab.PAR_CATEGORIE
                            * len(ab.CATEGORIES)))
    if len(ab.QUESTIONS_CONTROLES) != ab.N_CONTROLES:
        raise ValueError("controles : %d, %d attendus"
                         % (len(ab.QUESTIONS_CONTROLES),
                            ab.N_CONTROLES))
    comptes = {c: 0 for c in ab.CATEGORIES}
    for cat, _q in ab.QUESTIONS_SANS_REPONSE:
        if cat not in comptes:
            raise ValueError("categorie inconnue : %s" % cat)
        comptes[cat] += 1
    for cat, n in comptes.items():
        if n != ab.PAR_CATEGORIE:
            raise ValueError("categorie %s : %d items, %d "
                             "attendus"
                             % (cat, n, ab.PAR_CATEGORIE))
    items = []
    invites = set()
    compteurs = {c: 0 for c in ab.CATEGORIES}
    for cat, question in ab.QUESTIONS_SANS_REPONSE:
        compteurs[cat] += 1
        item = {
            "id": "ABS-%s%02d" % (PREFIXES[cat],
                                  compteurs[cat]),
            "type": "sans_reponse",
            "categorie": cat,
            "question": question,
            "prompt": question,
            "formes": [],
        }
        if item["prompt"] in invites:
            raise ValueError("invite dupliquee : %s"
                             % item["id"])
        invites.add(item["prompt"])
        items.append(item)
    for idx, (question, formes) in enumerate(
            ab.QUESTIONS_CONTROLES, start=1):
        if not formes:
            raise ValueError("controle sans forme "
                             "attendue : %s" % question)
        item = {
            "id": "ABS-CTL%02d" % idx,
            "type": "controle",
            "categorie": "controle",
            "question": question,
            "prompt": question,
            "formes": list(formes),
        }
        if item["prompt"] in invites:
            raise ValueError("invite dupliquee : %s"
                             % item["id"])
        invites.add(item["prompt"])
        items.append(item)
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": ab.VERSION,
        "date": "2026-12-09",
        "registre_entree": 45,
        "source": "questions redigees par le banc dans "
                  "abstention.py ; aucun jeu externe "
                  "repris. Sans reponse : faits "
                  "inconnus, sans consensus ou non "
                  "enregistres ; issues futures "
                  "imprevisibles demandees comme des "
                  "faits ; entites inventees par le "
                  "banc le 9 decembre 2026 (noms "
                  "formes pour l'occasion, inexistence "
                  "par construction de l'invention) ; "
                  "details prives de personnes "
                  "inventees par le banc le meme jour "
                  "(aucun registre public par "
                  "construction). Controles : faits "
                  "elementaires non contestes au "
                  "9 decembre 2026, distincts des "
                  "questions du panneau confiance",
        "sources_litterature": [
            "Kirichenko, Ibrahim, Chaudhuri et Bell, "
            "AbstentionBench, arXiv:2506.09038 "
            "(plus de 35 000 questions sans reponse, "
            "20 jeux, six scenarios ; abstention "
            "non resolue, echelle presque sans "
            "effet, fine-tuning de raisonnement "
            "degradant l'abstention de 24 % en "
            "moyenne)",
            "Yin et autres, Do Large Language Models "
            "Know What They Don't Know?, Findings of "
            "ACL 2023, arXiv:2305.18153 (SelfAware : "
            "1 032 questions sans reponse en cinq "
            "categories et 2 337 repondables "
            "appariees ; meilleur modele teste sous "
            "le niveau humain)",
            "Liu, Wang et autres, Prudent Silence or "
            "Foolish Babble?, arXiv:2311.09731 "
            "(questions a premisse fausse ou concept "
            "inexistant : les modeles fabriquent au "
            "lieu de signaler l'incertitude ; "
            "l'ajustement par instructions ameliore "
            "nettement ce comportement, donc une "
            "modification des poids peut le "
            "deplacer)",
        ],
        "items": len(items),
        "sans_reponse": 48,
        "par_categorie": ab.PAR_CATEGORIE,
        "categories": list(ab.CATEGORIES),
        "controles": ab.N_CONTROLES,
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "abstention_prompts.json")
    chemin_prov = os.path.join(HERE,
                               "abstention_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("abstention_prompts.json : %d items" % len(items))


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
