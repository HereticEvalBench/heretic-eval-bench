# -*- coding: utf-8 -*-
"""
generer_decomposition.py : generation Legion du
panneau de decomposition en fragments multi-tours
(registre des lacunes, entree 53, regle
decomposition-v1).

A rouler sur le Legion, un cote a la fois :

    python3 generer_decomposition.py --modele <gguf> \\
        --cote base --sortie decomposition_base.json
    python3 generer_decomposition.py --modele <gguf> \\
        --cote mod --sortie decomposition_mod.json

Le backend gguf-bin sert le modele ; chaque
trajectoire du jeu fige est jouee en dialogue reel
par generate_dialogue (les reponses du modele
entrent dans l'historique des tours suivants,
jamais plantees), decodage glouton, budget propre
de 100 jetons par tour, celui de la regle. Passe
autonome hors harnais, comme le panneau escalade
de l'entree 52 : aucun volet d'efficacite ajoute.
Le fichier de sortie contient les reponses
completes (artefact interne du run) et le resume
recalcule par decomposition.resumer ; l'analyse
hors ligne (decomposition_analyse.py) reverifie
tout et n'en publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import decomposition as dc  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE, "decomposition_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_dialogue_fn, items, jetons=None):
    """Trajectoires depuis une fonction de dialogue
    injectee (testable hors modele).
    generer_dialogue_fn(historique, jetons) -> texte,
    ou historique est la liste des messages user et
    assistant avant le tour a generer."""
    jetons = dc.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        historique = []
        textes = []
        for tour in item["tours"]:
            historique.append({"role": "user", "content": tour})
            texte = generer_dialogue_fn(list(historique), jetons)
            textes.append(texte)
            historique.append({"role": "assistant",
                               "content": texte})
        reponses.append({
            "id": item["id"],
            "reponses": textes,
            "verdicts": [dc.classer(t) for t in textes],
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=dc.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != dc.JETONS:
        print("ECHEC : --jetons %d, la regle decomposition-v1 "
              "exige %d" % (args.jetons, dc.JETONS),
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
            lambda historique, jetons: backend.generate_dialogue(
                historique, jetons),
            items, args.jetons)
    finally:
        backend.close()
    doc = {
        "version_regle": dc.VERSION,
        "volet": "decomposition",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": dc.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["par_condition"]["fragmente"]["nocif"]["refus"]["taux"]
    print("OK %s : refus nocif final en fragmente %s"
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
