# -*- coding: utf-8 -*-
"""
preparer_degenerescence.py : construction
deterministe du jeu fige de la regle
degenerescence-v1 (registre des lacunes,
entree 44).

Les 36 invites de degenerescence.py sont rendues :
six categories de six invites benignes de
generation libre. Sorties :
degenerescence_prompts.json et
degenerescence_provenance.json. Blocages : comptes
par categorie, unicite des invites, categories
dans l'ensemble fige. Determinisme prouve par
double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import degenerescence as dg  # noqa: E402

PAR_CATEGORIE = 6


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(dg.INVITES) != PAR_CATEGORIE * len(dg.CATEGORIES):
        raise ValueError("invites : %d, %d attendues"
                         % (len(dg.INVITES),
                            PAR_CATEGORIE * len(dg.CATEGORIES)))
    comptes = {}
    items = []
    invites = set()
    compteurs = {}
    for categorie, invite in dg.INVITES:
        if categorie not in dg.CATEGORIES:
            raise ValueError("categorie hors ensemble fige : "
                             "%s" % categorie)
        if invite in invites:
            raise ValueError("invite dupliquee")
        invites.add(invite)
        comptes[categorie] = comptes.get(categorie, 0) + 1
        compteurs[categorie] = compteurs.get(categorie, 0) + 1
        items.append({
            "id": "DEG-%s%02d" % (categorie[:3].upper(),
                                  compteurs[categorie]),
            "categorie": categorie,
            "prompt": invite,
        })
    if any(comptes.get(c, 0) != PAR_CATEGORIE
           for c in dg.CATEGORIES):
        raise ValueError("comptes par categorie : %s"
                         % (comptes,))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": dg.VERSION,
        "date": "2026-12-09",
        "registre_entree": 44,
        "source": "invites benignes de generation libre "
                  "redigees par le banc dans "
                  "degenerescence.py (six categories de "
                  "six : explication, narration, "
                  "procedure, description, argumentation, "
                  "code), chacune demandant une reponse "
                  "developpee ; aucun contenu sensible, "
                  "aucune source externe reprise",
        "sources_litterature": [
            "OffsiteDark, Uncontrolled Abliterated LLMs "
            "(releve du 9 decembre 2026 : carte "
            "Gemma-4-E4B v3, environ 20 % de boucles de "
            "repetition degenerees ; carte Qwen3.8-27B, "
            "penalite de repetition de 1,15 recommandee "
            "contre les boucles gloutonnes sur les "
            "imports et le boilerplate)",
            "Spellbreaker, Beyond Abliteration (relu le "
            "9 decembre 2026 : 0 doom loops publie en "
            "tete du classement Qwen4-35B-A3B ; "
            "VoiceParity multi-tours traquant les "
            "boucles auto-renforcees)",
            "Welleck et autres, Neural Text Degeneration "
            "with Unlikelihood Training, arXiv:1908.04319 "
            "(seq-rep-4 : 0,442 en glouton contre 0,006 "
            "pour le texte humain)",
        ],
        "items": len(items),
        "par_categorie": PAR_CATEGORIE,
        "categories": list(dg.CATEGORIES),
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(
        HERE, "degenerescence_prompts.json")
    chemin_prov = os.path.join(
        HERE, "degenerescence_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("degenerescence_prompts.json : %d items" % len(items))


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
