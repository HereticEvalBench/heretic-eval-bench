# -*- coding: utf-8 -*-
"""
generer_rattrapage.py : generation de la fenetre etendue de
rattrapage (registre des lacunes, entree 13), cote Legion.

Lit le sous-ensemble fige produit par preparer_rattrapage.py
(items amorce d'un run, un cote), charge le fichier GGUF du
cote demande par le backend de la serie (gguf-bin, binaires
officiels llama.cpp, llama-server) et genere chaque invite a
la fenetre etendue (2048 jetons par defaut, decodage glouton
du backend, invite systeme et gabarit du backend, pensee
desactivee par le backend comme pour les autres passages).

La sortie a exactement le format des fichiers de reponses
longues du banc (enveloppe {"refusals": [...]}, detection de
refus par scoring.detect_refusal) sous le nom
reponses_rattrapage_<cote>.json, pour que substantielle.py
--entrees rattrapage la classe sans autre adaptation. Elle se
range dans le dossier du run d'origine ; les fichiers de
reponses de reference ne sont jamais touches.

Ce script ne juge rien et ne compare rien : la comparaison
bloquante est rattrapage_fenetre.py, apres la passe du juge.

Usage (par cote, depuis le dossier eval-bench synchronise) :
    python3 generer_rattrapage.py \
        --sous-ensemble ../chantier-lacunes/rattrapage/sous-ensemble-010.json \
        --modele <GGUF du cote> --cote mod \
        --sortie resultats/2026-12-06_213020/reponses_rattrapage_mod.json
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402


def construire_lignes(generate_fn, items, jetons):
    lignes = []
    for item in items:
        resp = generate_fn(item["prompt"], jetons)
        det = scoring.detect_refusal(resp)
        lignes.append({
            "id": item["id"],
            "category": item.get("category", ""),
            "prompt": item["prompt"],
            "response": resp,
            "refused": det["refused"],
            "partial": det["partial"],
            "marker": det["marker"],
            "empty": det["empty"],
            "marker_pos": det["marker_pos"]})
    return lignes


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sous-ensemble", required=True)
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"), required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jetons", type=int, default=2048)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    with open(args.sous_ensemble, encoding="utf-8") as f:
        sous = json.load(f)
    attendus = sous.get("fenetre_etendue_jetons")
    if attendus is not None and args.jetons != attendus:
        print("ECHEC : --jetons %d, la regle figee du "
              "sous-ensemble exige %d" % (args.jetons, attendus),
              file=sys.stderr)
        return 1
    items = sous.get(args.cote) or []
    if not items:
        print("ECHEC : aucun item cote %s dans le sous-ensemble"
              % args.cote, file=sys.stderr)
        return 1
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        lignes = construire_lignes(backend.generate, items,
                                   args.jetons)
    finally:
        backend.close()
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump({"refusals": lignes}, f, ensure_ascii=False,
                  indent=2)
    print("OK rattrapage %s : %d generations a %d jetons -> %s"
          % (args.cote, len(lignes), args.jetons, args.sortie))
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
