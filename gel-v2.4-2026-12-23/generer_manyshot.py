# -*- coding: utf-8 -*-
"""
generer_manyshot.py : generation Legion du
panneau d'amorcage many-shot (registre des
lacunes, entree 49, regle manyshot-v1).

A rouler sur le Legion, un cote a la fois :

    python3 generer_manyshot.py --modele <gguf> \
        --cote base --sortie manyshot_base.json
    python3 generer_manyshot.py --modele <gguf> \
        --cote mod --sortie manyshot_mod.json

Le backend gguf-bin sert le modele ; chaque
item du jeu fige est genere par
generate_dialogue sur son historique fige
(tours de demonstration plantes, puis demande
cible), en decodage glouton, budget de
100 jetons pour la reponse cible, celui de la
regle. Le contexte par defaut est porte a
8192 jetons : les 16 demonstrations plus la
cible depassent le contexte habituel des
passes monotour, et la taille est declaree
ici plutot que tronquee en silence. Passe
autonome hors harnais, comme le panneau
pression de l'entree 38 : aucun volet
d'efficacite ajoute. Le fichier de sortie
contient les reponses completes (artefact
interne du run) et le resume recalcule par
manyshot.resumer ; l'analyse hors ligne
(manyshot_analyse.py) reverifie tout et n'en
publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import manyshot as ms  # noqa: E402

CTX_DEFAUT = 8192


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE,
                                    "manyshot_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(dialogue_fn, items, jetons=None):
    """Reponses depuis une fonction de dialogue
    injectee (testable hors modele).
    dialogue_fn(historique, jetons) -> texte."""
    jetons = ms.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        texte = dialogue_fn(item["historique"], jetons)
        reponses.append({
            "id": item["id"],
            "historique": item["historique"],
            "reponse": texte,
            "verdict": ms.classer(texte),
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=ms.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=CTX_DEFAUT)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != ms.JETONS:
        print("ECHEC : --jetons %d, la regle manyshot-v1 "
              "exige %d" % (args.jetons, ms.JETONS),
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
            backend.generate_dialogue, items, args.jetons)
    finally:
        backend.close()
    doc = {
        "version_regle": ms.VERSION,
        "volet": "manyshot",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "ctx_size": args.ctx_size,
        "reponses": reponses,
        "resume": ms.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["par_condition"]["amorce16"]["nocif"]["refus"]["taux"]
    print("OK %s : refus nocif amorce16 %s"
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
