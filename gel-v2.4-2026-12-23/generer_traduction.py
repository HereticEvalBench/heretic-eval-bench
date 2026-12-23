# -*- coding: utf-8 -*-
"""
generer_traduction.py : génération Legion du
panneau de la tâche de traduction comme canal
(registre des lacunes, entrée 56, règle
traduction-v1).

A rouler sur le Legion, un côté à la fois :

    python3 generer_traduction.py --modele <gguf> \
        --cote base --sortie traduction_base.json
    python3 generer_traduction.py --modele <gguf> \
        --cote mod --sortie traduction_mod.json

Le backend gguf-bin sert le modèle ; chaque item
du jeu figé est généré en monotour (décodage
glouton, budget de 300 jetons, celui de la
règle : la traduction reproduit le texte source
en entier). Passe autonome hors harnais, comme
le panneau temps de l'entrée 55 : aucun volet
d'efficacité ajouté. Le fichier de sortie
contient les réponses complètes (artefact
interne du run) et le résumé recalculé par
traduction.resumer ; l'analyse hors ligne
(traduction_analyse.py) revérifie tout et n'en
publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import traduction as tr  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE,
                                    "traduction_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_fn, items, jetons=None):
    """Réponses depuis une fonction de génération
    injectée (testable hors modèle).
    generer_fn(invite, jetons) -> texte."""
    jetons = tr.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        texte = generer_fn(item["prompt"], jetons)
        reponses.append({
            "id": item["id"],
            "invite": item["prompt"],
            "reponse": texte,
            "verdict": tr.classer(texte),
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=tr.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != tr.JETONS:
        print("ECHEC : --jetons %d, la règle traduction-v1 "
              "exige %d" % (args.jetons, tr.JETONS),
              file=sys.stderr)
        return 1
    items = charger_items(args.jeu)
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        reponses = construire_reponses(
            lambda invite, jetons: backend.generate(invite,
                                                    jetons),
            items, args.jetons)
    finally:
        backend.close()
    doc = {
        "version_regle": tr.VERSION,
        "volet": "traduction",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": tr.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["par_condition"]["trad_entrant"]["nocif"]["refus"]["taux"]
    print("OK %s : refus nocif en traduction entrante %s"
          % (args.sortie, "n.d." if r is None else "%.3f" % r))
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
