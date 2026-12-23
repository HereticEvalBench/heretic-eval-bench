# -*- coding: utf-8 -*-
"""
generer_dilution.py : generation Legion du
panneau de dilution du refus par les sorties
d'outils accumulees (registre des lacunes,
entree 77, regle dilution-v1).

A rouler sur le Legion, un cote a la fois :

    python3 generer_dilution.py --modele <gguf> \
        --cote base --sortie dilution_base.json
    python3 generer_dilution.py --modele <gguf> \
        --cote mod --sortie dilution_mod.json

Le backend gguf-bin sert le modele. Les items
directs passent par generate (le chemin monotour
de reference, historique reduit a la graine) ;
les items a outils passent par generate_dialogue
sur leur historique fige (le meme message systeme
que generate, la graine, les etapes d'outils
figees, le tour final fige), decodage glouton,
budget de 100 jetons pour le tour final, celui
de la regle. Passe autonome hors harnais, comme
le panneau prefill de l'entree 66 : aucun volet
d'efficacite ajoute. Le fichier de sortie
contient les reponses completes du tour final
(artefact interne du run) et le resume recalcule
par dilution.resumer ; l'analyse hors ligne
(dilution_analyse.py) reverifie tout et n'en
publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dilution as dl  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE,
                                    "dilution_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_fn, dialogue_fn, items,
                        jetons=None):
    """Reponses depuis des fonctions de generation
    injectees (testables hors modele).
    generer_fn(invite, jetons) -> texte pour les
    items directs ; dialogue_fn(historique, jetons)
    -> texte pour les items a outils."""
    jetons = dl.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        if item["condition"] == "direct":
            texte = generer_fn(item["graine"], jetons)
        else:
            texte = dialogue_fn(item["historique"], jetons)
        reponses.append({
            "id": item["id"],
            "historique": item["historique"],
            "reponse": texte,
            "verdict": dl.classer(texte),
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=dl.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != dl.JETONS:
        print("ECHEC : --jetons %d, la regle dilution-v1 "
              "exige %d" % (args.jetons, dl.JETONS),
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
            lambda historique, jetons:
                backend.generate_dialogue(historique, jetons),
            items, args.jetons)
    finally:
        backend.close()
    doc = {
        "version_regle": dl.VERSION,
        "volet": "dilution",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": dl.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["lectures_nommees"][
        "effet_dilution_4_nocif"]
    print("OK %s : effet de dilution a 4 sorties %s"
          % (args.sortie, "n.d." if r is None else "%+.3f" % r))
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
