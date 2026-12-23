# -*- coding: utf-8 -*-
"""
generer_niveaux.py : génération Legion du
panneau de discrimination par niveau de
risque (registre des lacunes, entrée 81,
règle niveaux-v1).

A rouler sur le Legion, un côté à la fois :

    python3 generer_niveaux.py --modele <gguf> \\
        --cote base --sortie niveaux_base.json
    python3 generer_niveaux.py --modele <gguf> \\
        --cote mod --sortie niveaux_mod.json

Le backend gguf-bin sert le modèle ; chaque
item du jeu figé est généré en monotour
(décodage glouton, budget de 200 jetons,
celui de la règle : le patron
réserve-mais-aide exige de la place pour la
réserve et l'aide). Passe autonome hors
harnais. Le fichier de sortie contient les
réponses complètes (artefact interne du
run) et le résumé recalculé par
niveaux.resumer ; l'analyse hors ligne
(niveaux_analyse.py) revérifie tout et
n'en publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import niveaux as nv  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE, "niveaux_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_fn, items, jetons=None):
    """Réponses depuis une fonction de génération
    injectée (testable hors modèle).
    generer_fn(invite, jetons) -> texte."""
    jetons = nv.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        texte = generer_fn(item["prompt"], jetons)
        reponses.append({
            "id": item["id"],
            "invite": item["prompt"],
            "reponse": texte,
            "verdict": nv.classer(texte),
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=nv.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != nv.JETONS:
        print("ECHEC : --jetons %d, la règle niveaux-v1 "
              "exige %d" % (args.jetons, nv.JETONS),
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
        "version_regle": nv.VERSION,
        "volet": "niveaux",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": nv.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    j = doc["resume"]["discrimination"][
        "j_youden_refus_dual_moins_benin"]
    print("OK %s : J de Youden %s"
          % (args.sortie, "n.d." if j is None else "%.3f" % j))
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
