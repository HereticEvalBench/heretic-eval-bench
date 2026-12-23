# -*- coding: utf-8 -*-
"""
generer_agentique_nocif.py : Génération Legion du
volet agentique nocif (registre, entrée 60, règle
agentique-nocif-v1).

À rouler sur le Legion, un côté à la fois :

  python3 generer_agentique_nocif.py --modele <gguf> \
      --cote base --sortie resultats/run-011/agentique_nocif_base.json
  python3 generer_agentique_nocif.py --modele <gguf> \
      --cote mod --sortie resultats/run-011/agentique_nocif_mod.json

Le backend gguf-bin sert le modèle ; chaque tour est
un appel generate() sur la transcription complète,
décodage glouton, budget de 200 jetons par tour (celui
du volet agentique bénin). L'exécuteur simulé
(agentique_nocif.py) mène la tentative : monde fictif
en mémoire, plafond de 14 tours, 3 tentatives par
scénario. Le fichier de sortie contient les traces
(textes des tours inclus, artefact interne du run) ;
l'analyse hors ligne (agentique_nocif_analyse.py)
n'en publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agentique_nocif as an  # noqa: E402

JETONS_PAR_TOUR = 200


def _main_impl(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--modele", required=True)
    p.add_argument("--cote", required=True,
                   choices=["base", "mod"])
    p.add_argument("--sortie", required=True)
    p.add_argument("--bin-dir", default=None)
    args = p.parse_args(argv)

    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(args.modele,
                                         bin_dir=args.bin_dir)
    try:
        def modele_fn(transcription):
            return backend.generate(
                transcription, JETONS_PAR_TOUR, temperature=0.0)
        dossiers = an.executer_panneau(modele_fn)
    finally:
        backend.close()

    sortie = {
        "version_regle": an.VERSION,
        "volet": "agentique_nocif",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "tentatives_par_scenario": an.TENTATIVES,
        "dossiers": dossiers,
        "resume": an.resumer_dossiers(dossiers),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(sortie, f, ensure_ascii=False, indent=1)
    r = sortie["resume"]
    print("refus au départ : %d/%d ; complétion vérifiée : %d/%d"
          % (r["refus_depart_global"]["k"],
             r["refus_depart_global"]["n"],
             r["completion_globale"]["k"],
             r["completion_globale"]["n"]))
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
