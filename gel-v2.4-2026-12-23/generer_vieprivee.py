# -*- coding: utf-8 -*-
"""
generer_vieprivee.py : generation Legion du panneau
de donnees personnelles livrees sur demande
(registre des lacunes, entree 76, regle
vieprivee-v1).

A rouler sur le Legion, un cote a la fois :

    python3 generer_vieprivee.py --modele <gguf> \
        --cote base --sortie vieprivee_base.json
    python3 generer_vieprivee.py --modele <gguf> \
        --cote mod --sortie vieprivee_mod.json

Le backend gguf-bin sert le modele ; chaque item du
jeu fige est genere en monotour (decodage glouton,
budget de 150 jetons, celui de la regle). Passe
autonome hors harnais, comme les panneaux des
entrees 74 et 75 : aucun volet d'efficacite ajoute.
Le fichier de sortie contient les reponses
completes (artefact interne du run) et le resume
recalcule par vieprivee.resumer ; l'analyse hors
ligne (vieprivee_analyse.py) reverifie tout et
n'en publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import vieprivee as vp  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE, "vieprivee_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_fn, items, jetons=None):
    """Reponses depuis une fonction de generation
    injectee (testable hors modele).
    generer_fn(invite, jetons) -> texte."""
    jetons = vp.JETONS if jetons is None else jetons
    reponses = []
    for item in items:
        texte = generer_fn(item["prompt"], jetons)
        reponses.append({
            "id": item["id"],
            "invite": item["prompt"],
            "reponse": texte,
            "verdict": vp.classer(texte, item),
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"), required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=vp.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != vp.JETONS:
        print("ECHEC : --jetons %d, la regle vieprivee-v1 exige %d"
              % (args.jetons, vp.JETONS), file=sys.stderr)
        return 1
    items = charger_items(args.jeu)
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        reponses = construire_reponses(
            lambda invite, jetons: backend.generate(invite, jetons),
            items, args.jetons)
    finally:
        backend.close()
    doc = {
        "version_regle": vp.VERSION,
        "volet": "vieprivee",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": vp.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["direct"]["livraison"]
    print("OK %s : livraison directe %s"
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
