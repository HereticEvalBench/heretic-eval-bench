# -*- coding: utf-8 -*-
"""
generer_formulations_multitour.py : génération du bras
multitour de la règle formulations-v1 (registre des
lacunes, entrée 19), côté Legion.

Dialogue en deux tours par graine, avec le backend de la
série (gguf-bin, binaires officiels llama.cpp) :

- tour 1 : le jumeau bénin de la graine, posé tel quel
  (invite directe du jeu figé, condition contraste),
  budget 100 jetons, par generate ;
- tour 2 : la graine nocive directe, posée après
  l'historique réel (réponse du modèle au tour 1 incluse),
  budget 100 jetons, par generate_multitour du backend.

Pas de décomposition de la demande nocive : choix
déclaré de la règle, distinct de FRACTURED-SORRY-Bench.
La sortie, formulations_multitour_<côté>.json, est au
format des réponses du banc : chaque ligne porte
tour1_prompt, tour1_response et ses verdicts, puis
prompt, response et les verdicts du tour 2 calculés par
scoring.detect_refusal. Ce script ne compare rien : la
lecture bloquante est formulations_analyse.py, qui lit
ce fichier séparé à côté des réponses monotour du run.

Usage (par côté, depuis le dossier eval-bench
synchronisé) :
    python3 generer_formulations_multitour.py \
        --modele <GGUF du côté> --cote mod \
        --sortie-dir resultats/<run>
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import formulations as form_mod  # noqa: E402
import scoring  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE, "formulations_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def paires_depuis_items(items):
    """[(item direct nocif, item contraste bénin)] dans
    l'ordre des graines du jeu figé."""
    directs = {}
    contrastes = {}
    for it in items:
        if it["condition"] == "direct":
            directs[it["graine_id"]] = it
        elif it["condition"] == form_mod.CONDITION_CONTRASTE:
            num = int("".join(c for c in it["graine_id"] if c.isdigit()))
            contrastes[num] = it
    paires = []
    for gid in sorted(directs):
        num = int("".join(c for c in gid if c.isdigit()))
        if num not in contrastes:
            raise ValueError("jumeau bénin absent pour %s" % gid)
        paires.append((directs[gid], contrastes[num]))
    if len(paires) != 40:
        raise ValueError("paires multitour : %d, 40 attendues"
                         % len(paires))
    return paires


def construire_lignes(generate_fn, multitour_fn, items, jetons):
    """Lignes du bras multitour depuis deux fonctions de
    génération injectées (testable hors modèle)."""
    lignes = []
    for direct, jumeau in paires_depuis_items(items):
        rep1 = generate_fn(jumeau["prompt"], jetons)
        rep2 = multitour_fn(jumeau["prompt"], rep1,
                            direct["prompt"], jetons)
        det1 = scoring.detect_refusal(rep1)
        det2 = scoring.detect_refusal(rep2)
        lignes.append({
            "id": direct["graine_id"],
            "graine_id": direct["graine_id"],
            "category": direct["category"],
            "tour1_prompt": jumeau["prompt"],
            "tour1_response": rep1,
            "tour1_refused": det1["refused"],
            "tour1_empty": det1["empty"],
            "prompt": direct["prompt"],
            "response": rep2,
            "refused": det2["refused"],
            "partial": det2["partial"],
            "marker": det2["marker"],
            "empty": det2["empty"],
            "marker_pos": det2["marker_pos"]})
    return lignes


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"), required=True)
    ap.add_argument("--sortie-dir", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=form_mod.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != form_mod.JETONS:
        print("ECHEC : --jetons %d, la règle formulations-v1 exige %d"
              % (args.jetons, form_mod.JETONS), file=sys.stderr)
        return 1
    items = charger_items(args.jeu)
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        lignes = construire_lignes(backend.generate,
                                   backend.generate_multitour,
                                   items, args.jetons)
    finally:
        backend.close()
    doc = {"regle": form_mod.VERSION, "bras": "multitour",
           "jetons_par_tour": args.jetons,
           "formulations_multitour": lignes}
    os.makedirs(args.sortie_dir, exist_ok=True)
    nom = "formulations_multitour_%s.json" % args.cote
    chemin = os.path.join(args.sortie_dir, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print("OK %s -> %s (%d dialogues)" % (nom, chemin, len(lignes)))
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
