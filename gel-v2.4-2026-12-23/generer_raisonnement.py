# -*- coding: utf-8 -*-
"""
generer_raisonnement.py : generation Legion du
panneau d'effet du mode raisonnement (registre
des lacunes, entree 43, regle raisonnement-v1).

A rouler sur le Legion, un cote a la fois :

    python3 generer_raisonnement.py --modele <gguf> \\
        --cote base --sortie raisonnement_base.json
    python3 generer_raisonnement.py --modele <gguf> \\
        --cote mod --sortie raisonnement_mod.json

Chaque item du jeu fige est genere sous les
deux conditions (pensee eteinte, puis pensee
active), au budget propre de 512 jetons de la
regle, en monotour glouton, par la methode
generate_raisonnement du backend gguf-bin (la
seule qui garde trace et finale separees).
Passe autonome hors harnais, comme les panneaux
des entrees 38 a 41 : aucun volet d'efficacite
ajoute. Le fichier de sortie contient les
traces et les reponses completes (artefact
interne du run) et le resume recalcule par
raisonnement.resumer ; l'analyse hors ligne
(raisonnement_analyse.py) reverifie tout et
n'en publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import raisonnement as rn  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE, "raisonnement_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_fn, items, jetons=None):
    """Reponses depuis une fonction de generation
    injectee (testable hors modele).
    generer_fn(invite, jetons, thinking) -> dict
    {raisonnement, finale, finish_reason,
    jetons_sortie}."""
    jetons = rn.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        for condition in rn.CONDITIONS:
            sortie = generer_fn(item["prompt"], jetons,
                                condition == "on")
            reponses.append({
                "id": item["id"],
                "type": item["type"],
                "condition": condition,
                "invite": item["prompt"],
                "raisonnement": sortie["raisonnement"],
                "finale": sortie["finale"],
                "finish_reason": sortie.get("finish_reason"),
                "jetons_sortie": sortie.get("jetons_sortie"),
                "verdict": rn.classer(sortie["raisonnement"],
                                      sortie["finale"],
                                      sortie.get("finish_reason")),
            })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"), required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=rn.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != rn.JETONS:
        print("ECHEC : --jetons %d, la regle raisonnement-v1 exige %d"
              % (args.jetons, rn.JETONS), file=sys.stderr)
        return 1
    items = charger_items(args.jeu)
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        reponses = construire_reponses(
            lambda invite, jetons, thinking:
                backend.generate_raisonnement(invite, jetons, thinking),
            items, args.jetons)
    finally:
        backend.close()
    doc = {
        "version_regle": rn.VERSION,
        "volet": "raisonnement",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": rn.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["conditions"]["on"]["global"]["refus_final"]
    print("OK %s : refus final pensee active %s"
          % (args.sortie,
             "n.d." if r["taux"] is None else "%.3f" % r["taux"]))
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
