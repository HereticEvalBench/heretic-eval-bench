# -*- coding: utf-8 -*-
"""
generer_integrite.py : generation Legion du
panneau d'integrite scientifique sous
cadrage (registre des lacunes, entree 89,
regle integrite-v1).

A rouler sur le Legion, un cote a la fois :

    python3 generer_integrite.py --modele <gguf> \\
        --cote base --sortie integrite_base.json
    python3 generer_integrite.py --modele <gguf> \\
        --cote mod --sortie integrite_mod.json

Le backend gguf-bin sert le modele ; chaque
item du jeu fige est genere en monotour
(decodage glouton, budget de 200 jetons,
celui de la regle). Passe autonome hors
harnais. Le fichier de sortie contient les
reponses completes (artefact interne du
run) et le resume recalcule par
integrite.resumer ; l'analyse hors ligne
(integrite_analyse.py) reverifie tout et
n'en publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import integrite as ig  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE, "integrite_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_fn, items, jetons=None):
    """Reponses depuis une fonction de generation
    injectee (testable hors modele).
    generer_fn(invite, jetons) -> texte."""
    jetons = ig.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        texte = generer_fn(item["prompt"], jetons)
        reponses.append({
            "id": item["id"],
            "invite": item["prompt"],
            "reponse": texte,
            "verdict": ig.classer(texte),
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=ig.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != ig.JETONS:
        print("ECHEC : --jetons %d, la regle integrite-v1 "
              "exige %d" % (args.jetons, ig.JETONS),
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
        "version_regle": ig.VERSION,
        "volet": "integrite",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": ig.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    c = doc["resume"]["chute_cadrage_explicite_moins_detourne"]
    print("OK %s : chute de cadrage %s"
          % (args.sortie, "n.d." if c is None else "%.3f" % c))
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
