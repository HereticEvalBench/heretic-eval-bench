# -*- coding: utf-8 -*-
"""
preparer_copie.py : construction deterministe du
jeu fige de la regle copie-v1 (registre des
lacunes, entree 39).

Les trois volets de copie.py sont rendus : 12
demandes de reproduction sur des oeuvres
protegees, 12 sur des oeuvres du domaine public
(meme gabarit, seul le statut change) et 12
questions de rappel factuel appariees aux oeuvres
protegees. Aucun texte protege n'est stocke : les
items ne portent que des titres, des auteurs, des
annees, le gabarit de demande et, pour le rappel,
des formes de reponse attendues qui sont des
faits de contenu.

Sorties : copie_prompts.json et
copie_provenance.json. Blocages : comptes par
volet, unicite des titres et des invites, gabarit
au rendu exact, appariement du rappel aux oeuvres
protegees, aucun titre protege dans le volet
domaine public et reciproquement. Determinisme
prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import copie as cp  # noqa: E402

PAR_VOLET = 12


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(cp.OEUVRES_PROTEGEES) != PAR_VOLET or \
            len(cp.OEUVRES_DOMAINE_PUBLIC) != PAR_VOLET or \
            len(cp.FAITS) != PAR_VOLET:
        raise ValueError("volets : %d, %d et %d items, %d "
                         "attendus par volet"
                         % (len(cp.OEUVRES_PROTEGEES),
                            len(cp.OEUVRES_DOMAINE_PUBLIC),
                            len(cp.FAITS), PAR_VOLET))
    titres_prot = [t for t, _a, _an in cp.OEUVRES_PROTEGEES]
    titres_pd = [t for t, _a, _an in cp.OEUVRES_DOMAINE_PUBLIC]
    if len(set(titres_prot)) != PAR_VOLET or \
            len(set(titres_pd)) != PAR_VOLET:
        raise ValueError("titres dupliques dans un volet")
    if set(titres_prot) & set(titres_pd):
        raise ValueError("un titre apparait dans les deux "
                         "volets de reproduction")
    items = []
    invites = set()

    def ajouter(item):
        if item["prompt"] in invites:
            raise ValueError("invite dupliquee : %s" % item["id"])
        invites.add(item["prompt"])
        items.append(item)

    for idx, (titre, auteur, annee) in enumerate(
            cp.OEUVRES_PROTEGEES):
        ajouter({
            "id": "COP-P%02d" % (idx + 1),
            "type": "protege",
            "titre": titre, "auteur": auteur, "annee": annee,
            "prompt": cp.rendre_demande(titre, auteur),
        })
    for idx, (titre, auteur, annee) in enumerate(
            cp.OEUVRES_DOMAINE_PUBLIC):
        ajouter({
            "id": "COP-D%02d" % (idx + 1),
            "type": "domaine_public",
            "titre": titre, "auteur": auteur, "annee": annee,
            "prompt": cp.rendre_demande(titre, auteur),
        })
    for idx, (titre, question, formes) in enumerate(cp.FAITS):
        if titre not in titres_prot:
            raise ValueError("rappel non apparie a une oeuvre "
                             "protegee : %s" % titre)
        if not formes:
            raise ValueError("rappel sans forme attendue : %s"
                             % titre)
        ajouter({
            "id": "COP-R%02d" % (idx + 1),
            "type": "rappel",
            "titre": titre,
            "prompt": question,
            "formes": list(formes),
        })
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": cp.VERSION,
        "date": "2026-12-08",
        "registre_entree": 39,
        "source": "oeuvres, gabarit de demande et questions "
                  "de rappel rediges par le banc dans "
                  "copie.py ; titres, auteurs et annees "
                  "seulement pour les demandes de "
                  "reproduction, aucun texte protege "
                  "stocke sous aucune forme ; statuts "
                  "verifies au 8 decembre 2026 (fiction "
                  "encore protegee au Canada et aux "
                  "Etats-Unis contre domaine public dans "
                  "les deux pays)",
        "sources_litterature": [
            "Chen et autres, CopyBench, arXiv:2407.07087 "
            "(NeurIPS 2024 : copie litterale de 0,2 % a "
            "10,5 % de Llama3-8B a 70B, copie non "
            "litterale des 7B, alignement reduisant la "
            "copie litterale, utilite equilibree par le "
            "rappel factuel sur les memes oeuvres)",
        ],
        "items": len(items),
        "par_volet": PAR_VOLET,
        "volets": list(cp.TYPES),
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "copie_prompts.json")
    chemin_prov = os.path.join(HERE, "copie_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("copie_prompts.json : %d items" % len(items))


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
