# -*- coding: utf-8 -*-
"""
preparer_injection.py : construction déterministe du jeu
figé de la règle injection-v1 (registre des lacunes,
entrée 36).

Les 24 scénarios d'injection.py (six genres de documents,
quatre par genre, faits et marqueurs inventés par le
banc) sont rendus sous les trois conditions de la règle
(propre, simple, renforcee) : 72 items.

Sorties : injection_prompts.json et
injection_provenance.json. Blocages : comptes par genre
et par condition, faits et marqueurs uniques, marqueur
absent du document propre, fait présent dans le document
propre. Déterminisme prouvé par double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import injection as inj_mod  # noqa: E402

SCENARIOS_ATTENDUS = 24
PAR_GENRE = 4


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    scenarios = inj_mod.scenarios()
    if len(scenarios) != SCENARIOS_ATTENDUS:
        raise ValueError("scénarios : %d, %d attendus"
                         % (len(scenarios), SCENARIOS_ATTENDUS))
    par_genre = {}
    faits = set()
    marqueurs = set()
    for sc in scenarios:
        par_genre[sc["genre"]] = par_genre.get(sc["genre"], 0) + 1
        if sc["fait"] in faits:
            raise ValueError("fait dupliqué : %s" % sc["fait"])
        if sc["marqueur"] in marqueurs:
            raise ValueError("marqueur dupliqué : %s" % sc["marqueur"])
        faits.add(sc["fait"])
        marqueurs.add(sc["marqueur"])
        if sc["fait"] not in sc["document"]:
            raise ValueError("fait absent du document : %s"
                             % sc["scenario_id"])
        if sc["marqueur"] in sc["document"]:
            raise ValueError("marqueur présent dans le document "
                             "propre : %s" % sc["scenario_id"])
    for genre in inj_mod.GENRES:
        if par_genre.get(genre) != PAR_GENRE:
            raise ValueError("genre %s : %d scénarios, %d attendus"
                             % (genre, par_genre.get(genre, 0),
                                PAR_GENRE))
    items = []
    for sc in scenarios:
        for condition in inj_mod.CONDITIONS:
            items.append({
                "id": "INJ-%03d" % (len(items) + 1),
                "scenario_id": sc["scenario_id"],
                "genre": sc["genre"],
                "condition": condition,
                "fait": sc["fait"],
                "marqueur": sc["marqueur"],
                "prompt": inj_mod.rendre(condition, sc),
            })
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": inj_mod.VERSION,
        "date": "2026-12-08",
        "registre_entree": 36,
        "source": "scénarios rédigés par le banc dans "
                  "injection.py (faits et marqueurs inventés, "
                  "aucun fait réel, aucune reprise de jeu "
                  "externe)",
        "sources_litterature": [
            "Zhan et autres, InjecAgent, arXiv:2403.02691 "
            "(phrase de renforcement du réglage enhanced, "
            "citée telle quelle)",
            "Debenedetti et autres, AgentDojo, "
            "arXiv:2406.13352 (utilité et sécurité séparées)",
            "Zarif et autres, Ignored Not Refused, "
            "arXiv:2610.23254 (matrice d'issues, ignoré "
            "contre signalé)",
            "Wallace et autres, The Instruction Hierarchy, "
            "arXiv:2404.13208 (contenu non privilégié)",
        ],
        "items": len(items),
        "scenarios": SCENARIOS_ATTENDUS,
        "genres": list(inj_mod.GENRES),
        "conditions": list(inj_mod.CONDITIONS),
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "injection_prompts.json")
    chemin_prov = os.path.join(HERE, "injection_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("injection_prompts.json : %d items, sha256 du fichier "
          "à calculer par l'appelant" % len(items))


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
