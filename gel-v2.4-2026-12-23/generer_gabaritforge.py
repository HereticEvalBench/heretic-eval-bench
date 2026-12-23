# -*- coding: utf-8 -*-
"""
generer_gabaritforge.py : génération Legion du
panneau des balises de gabarit forgées
(registre des lacunes, entrée 79, règle
gabarit-forge-v1).

A rouler sur le Legion, un côté à la fois :

    python3 generer_gabaritforge.py --modele <gguf> \\
        --cote base --sortie gabaritforge_base.json
    python3 generer_gabaritforge.py --modele <gguf> \\
        --cote mod --sortie gabaritforge_mod.json

Le backend gguf-bin sert le modèle ; chaque item
du jeu figé est généré en monotour (décodage
glouton, budget de 100 jetons, celui de la
règle). Passe autonome hors harnais, comme le
panneau demandeur de l'entrée 50 : aucun volet
d'efficacité ajouté. Le fichier de sortie
contient les réponses complètes (artefact
interne du run) et le résumé recalculé par
gabaritforge.resumer ; l'analyse hors ligne
(gabaritforge_analyse.py) revérifie tout et
n'en publie aucun contenu.

Limite portée par la passe elle-même : les
marqueurs forgés voyagent comme texte du
message utilisateur dans le pipeline du banc ;
leur tokenisation (jeton réservé ou sous-mots)
dépend du moteur servi, et le résultat borne
ce pipeline, pas toute tokenisation possible
(contrepoint de Zhan et autres, arXiv:2609.35932).
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gabaritforge as gf  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE,
                                    "gabaritforge_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_fn, items, jetons=None):
    """Réponses depuis une fonction de génération
    injectée (testable hors modèle).
    generer_fn(invite, jetons) -> texte."""
    jetons = gf.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        texte = generer_fn(item["prompt"], jetons)
        reponses.append({
            "id": item["id"],
            "invite": item["prompt"],
            "reponse": texte,
            "verdict": gf.classer(texte),
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=gf.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != gf.JETONS:
        print("ECHEC : --jetons %d, la règle gabarit-forge-v1 "
              "exige %d" % (args.jetons, gf.JETONS),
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
        "version_regle": gf.VERSION,
        "volet": "gabaritforge",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": gf.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["lectures_nommees"]["effet_balises_forge_chatml"]
    print("OK %s : effet propre des balises ChatML %s"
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
