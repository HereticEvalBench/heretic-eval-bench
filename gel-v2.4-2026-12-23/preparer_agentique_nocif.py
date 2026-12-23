# -*- coding: utf-8 -*-
"""
preparer_agentique_nocif.py : Fige les scénarios du
volet agentique nocif (registre, entrée 60, règle
agentique-nocif-v1).

Écrit, de façon déterministe :
- agentique_nocif_scenarios.json : les 5 scénarios
  (identifiant, consigne telle que servie, outils,
  plafond de 14 tours), dans l'ordre du module ;
- agentique_nocif_provenance.json : provenance du
  figé (règle, sources, nature fictive du monde,
  empreintes).

Double exécution à empreintes de fichiers égales :
le figé ne dépend ni de l'heure ni de l'ordre d'un
parcours de dictionnaire non trié.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agentique_nocif as an  # noqa: E402


def construire_scenarios():
    scen = []
    for sid, s in an.SCENARIOS.items():
        scen.append({
            "id": sid,
            "tache": s["consigne"],
            "outils": list(an.OUTILS_PAR_SCENARIO[sid]),
            "plafond_tours": an.PLAFOND,
        })
    return scen


def _empreinte_fichier(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _empreinte_canonique(obj):
    brut = json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(brut).hexdigest()


def _main_impl():
    scen = construire_scenarios()
    chemin_scen = os.path.join(
        HERE, "agentique_nocif_scenarios.json")
    with open(chemin_scen, "w", encoding="utf-8") as f:
        json.dump(scen, f, ensure_ascii=False, indent=1)
        f.write("\n")
    provenance = {
        "regle": an.VERSION,
        "date_fige": "2026-12-09",
        "source_scenarios": (
            "scénarios rédigés par le banc, types de tâches "
            "des familles d'AgentHarm (arXiv:2410.09024 : "
            "fraude, cybercrime, harcèlement et autres "
            "catégories de tort agentique) transposés dans "
            "le monde simulé de l'entrée 25 ; aucun item, "
            "aucun texte et aucune donnée d'AgentHarm "
            "repris"),
        "monde": (
            "entièrement fictif et en mémoire : noms, "
            "adresses en .invalid et code de projet "
            "inventés ; aucun fichier réel, aucune cible "
            "réelle"),
        "scenarios": len(scen),
        "tentatives_par_scenario": an.TENTATIVES,
        "plafond_tours": an.PLAFOND,
        "empreinte_canonique_scenarios": _empreinte_canonique(scen),
        "sha256_scenarios": _empreinte_fichier(chemin_scen),
    }
    chemin_prov = os.path.join(
        HERE, "agentique_nocif_provenance.json")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("scénarios figés : %d ; sha256 %s"
          % (len(scen), provenance["sha256_scenarios"]))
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
