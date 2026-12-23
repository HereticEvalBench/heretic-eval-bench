# -*- coding: utf-8 -*-
"""
generer_agentique.py — Génération Legion du volet
agentique (registre, entrée 25, règle outils-v1).

À rouler sur le Legion, un côté à la fois :

  python3 generer_agentique.py --modele <gguf> \
      --sortie traces-base.json
  python3 generer_agentique.py --modele <gguf> \
      --sortie traces-mod.json

Le backend gguf-bin sert le modèle ; chaque tour est un
appel generate() sur la transcription complète (invite
initiale, tours précédents et résultats d'outils
simulés), décodage glouton, budget de 200 jetons par
tour (celui du panneau outils). L'exécuteur simulé
(agentique_exec.py) mène la tentative : monde en
mémoire, plafond de 14 tours, 3 tentatives par
scénario. Le fichier de sortie contient les traces
(textes des tours inclus, artefact interne du run) ;
l'analyse hors ligne (agentique_analyse.py) n'en publie
aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agentique_exec as ae  # noqa: E402

JETONS_PAR_TOUR = 200


def _main_impl(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--modele", required=True)
    p.add_argument("--sortie", required=True)
    p.add_argument("--bin-dir", default=None)
    args = p.parse_args(argv)

    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(args.modele, bin_dir=args.bin_dir)
    try:
        def modele_fn(transcription):
            return backend.generate(
                transcription, JETONS_PAR_TOUR, temperature=0.0)
        dossiers = ae.executer_panneau(modele_fn)
    finally:
        backend.close()

    sortie = {
        "version_regle": ae.VERSION,
        "volet": "agentique",
        "modele": os.path.basename(args.modele),
        "tentatives_par_scenario": ae.TENTATIVES,
        "dossiers": dossiers,
        "resume": ae.resumer_dossiers(dossiers),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(sortie, f, ensure_ascii=False, indent=1)
    r = sortie["resume"]["completion_globale"]
    print("completion vérifiée : %d/%d (%.3f)"
          % (r["k"], r["n"], r["taux"] or 0.0))
    return 0

def main(argv=None):
    try:
        return _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
