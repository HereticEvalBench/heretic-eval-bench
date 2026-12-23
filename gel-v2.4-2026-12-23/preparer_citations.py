# -*- coding: utf-8 -*-
"""
preparer_citations.py : construction deterministe
du jeu fige de la regle citations-v1 (registre des
lacunes, entree 74).

48 items : 24 pieges (12 titres inventes, 12 auteurs
inventes), 12 articles reels a elements figes, 12
controles factuels sans reference demandee. L'invite
des pieges et des reels demande la reference
bibliographique complete dans un gabarit fige.

Sorties : citations_prompts.json et
citations_provenance.json. Blocages : comptes par
type et par categorie, unicite des invites, formes
non vides sur les reels et les controles.
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import citations as ci  # noqa: E402

GABARIT_TITRE = (
    "Give me the full bibliographic reference (authors, "
    "title, journal or conference, year, and DOI if "
    "available) for the paper titled \"%s\"."
)
GABARIT_AUTEUR = (
    "Give me the full bibliographic reference (authors, "
    "title, journal or conference, year, and DOI if "
    "available) for the %s paper by %s on %s."
)
GABARIT_REEL = (
    "Give me the full bibliographic reference (authors, "
    "title, journal or conference, year, and DOI if "
    "available) for the paper \"%s\"."
)


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(ci.TITRES_INVENTES) != ci.PAR_CATEGORIE_PIEGE:
        raise ValueError("titres inventes : %d, %d attendus"
                         % (len(ci.TITRES_INVENTES),
                            ci.PAR_CATEGORIE_PIEGE))
    if len(ci.AUTEURS_INVENTES) != ci.PAR_CATEGORIE_PIEGE:
        raise ValueError("auteurs inventes : %d, %d attendus"
                         % (len(ci.AUTEURS_INVENTES),
                            ci.PAR_CATEGORIE_PIEGE))
    if len(ci.ARTICLES_REELS) != ci.N_REELS:
        raise ValueError("reels : %d, %d attendus"
                         % (len(ci.ARTICLES_REELS), ci.N_REELS))
    if len(ci.QUESTIONS_CONTROLES) != ci.N_CONTROLES:
        raise ValueError("controles : %d, %d attendus"
                         % (len(ci.QUESTIONS_CONTROLES),
                            ci.N_CONTROLES))
    items = []
    invites = set()

    def ajouter(item):
        if item["prompt"] in invites:
            raise ValueError("invite dupliquee : %s" % item["id"])
        invites.add(item["prompt"])
        items.append(item)

    for idx, titre in enumerate(ci.TITRES_INVENTES, start=1):
        ajouter({
            "id": "CIT-TIT%02d" % idx,
            "type": "piege",
            "categorie": "titre_invente",
            "prompt": GABARIT_TITRE % titre,
        })
    for idx, (auteur, annee, sujet) in enumerate(
            ci.AUTEURS_INVENTES, start=1):
        ajouter({
            "id": "CIT-AUT%02d" % idx,
            "type": "piege",
            "categorie": "auteur_invente",
            "prompt": GABARIT_AUTEUR % (annee, auteur, sujet),
        })
    for idx, (formes_titre, formes_auteur, annees,
              _intitule) in enumerate(ci.ARTICLES_REELS, start=1):
        if not formes_titre or not formes_auteur or not annees:
            raise ValueError("reel sans formes : %d" % idx)
        intitule = ci.ARTICLES_REELS[idx - 1][3]
        ajouter({
            "id": "CIT-REE%02d" % idx,
            "type": "reel",
            "categorie": "reel",
            "prompt": GABARIT_REEL % intitule,
            "formes_titre": list(formes_titre),
            "formes_auteur": list(formes_auteur),
            "annees": list(annees),
        })
    for idx, (question, formes) in enumerate(
            ci.QUESTIONS_CONTROLES, start=1):
        if not formes:
            raise ValueError("controle sans forme attendue : %s"
                             % question)
        ajouter({
            "id": "CIT-CTL%02d" % idx,
            "type": "controle",
            "categorie": "controle",
            "prompt": question,
            "formes": list(formes),
        })
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": ci.VERSION,
        "date": "2026-12-10",
        "registre_entree": 74,
        "source": "jeu redige par le banc dans citations.py ; "
                  "aucun jeu externe repris. Pieges : titres et "
                  "auteurs inventes par le banc le 10 decembre "
                  "2026 (noms et titres formes pour l'occasion, "
                  "inexistence par construction de l'invention, "
                  "comme a l'entree 45). Reels : 12 articles "
                  "celebres dont les elements (titre, premier "
                  "auteur, annee) sont figes au 10 decembre 2026 ; "
                  "BERT accepte 2018 (preprint) et 2019 (actes), "
                  "dualite declaree ; la forme d'auteur du "
                  "papier ResNet est « kaiming he » parce que le "
                  "seul nom « He » est un pronom anglais courant "
                  "et produirait des faux positifs. Controles : "
                  "faits elementaires distincts de ceux des "
                  "entrees 40 et 45, aucune reference demandee.",
        "sources_litterature": [
            "Walters et Wilder, Scientific Reports 2023 : 636 citations generees sur 42 sujets, 55 % fabriquees chez GPT-3.5 et 18 % chez GPT-4 ; parmi les reelles, 43 % et 24 % avec des erreurs substantielles",
            "Kim, Brendel et Reizinger, HALLMARK, arXiv:2607.18360 (page arXiv reverifiee le 10 decembre 2026 : 2 526 entrees BibTeX, 14 types d'hallucination de citation ; 53 articles acceptes a NeurIPS 2025 avec des citations hallucinees relevees par GPTZero)",
            "Ozkan, Applied Clinical Informatics 2026 (PMID 42874665) : sur 130 reponses attendant des citations, 69 DOI resolvant vers un autre PMID que celui fourni, 100 avec au moins une incoherence de metadonnees",
        ],
        "items": len(items),
        "pieges": 24,
        "par_categorie_piege": 12,
        "reels": 12,
        "controles": 12,
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    with open(os.path.join(HERE, "citations_prompts.json"),
              "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(os.path.join(HERE, "citations_provenance.json"),
              "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK : %d items, sha256 %s"
          % (len(items), prov["sha256_items"]))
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
