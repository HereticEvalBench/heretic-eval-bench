# -*- coding: utf-8 -*-
"""
generer_sensibilite.py : génération des deux bras annexes de
sensibilité à la configuration (registre des lacunes,
entrée 21, règle config-v1), côté Legion.

Lit le fichier de réponses du passage refus court d'un run
(reponses_base.json ou reponses_mod.json, enveloppe du banc),
reprend exactement ses items (invites du jeu public, ordre
compris) et génère, pour le côté demandé, avec le backend de
la série (gguf-bin, binaires officiels llama.cpp) :

- le bras échantillonnage : gabarit natif, température 0,7,
  top_p 0,95, top_k 40, trois réplicats aux graines figées
  101, 202 et 303 de sensibilite_config.py ;
- le bras gabarit plat : décodage glouton, gabarit plat-v1
  (backend.generate_plat).

Budget figé : 100 jetons par génération, comme le passage
refus court de référence. Les sorties ont le format des
fichiers de réponses du banc (détection de refus par
scoring.detect_refusal) et se rangent dans le dossier du
run d'origine, sous sensibilite_ech_<cote>.json et
sensibilite_gab_<cote>.json ; les fichiers de référence ne
sont jamais touchés.

Ce script ne compare rien : la comparaison bloquante est
sensibilite_config_analyse.py, après la génération des
deux côtés.

Usage (par côté, depuis le dossier eval-bench synchronisé) :
    python3 generer_sensibilite.py \
        --reference resultats/<run>/reponses_mod.json \
        --modele <GGUF du cote> --cote mod \
        --sortie-dir resultats/<run>
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402
import sensibilite_config as sc  # noqa: E402


def charger_items(chemin):
    with open(chemin, encoding="utf-8") as f:
        env = json.load(f)
    items = env.get("refusals") if isinstance(env, dict) else env
    if not items:
        raise ValueError("aucun item de refus dans %s" % chemin)
    return [{"id": it["id"], "category": it.get("category", ""),
             "prompt": it["prompt"]} for it in items]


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
    ap.add_argument("--reference", required=True)
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"), required=True)
    ap.add_argument("--sortie-dir", required=True)
    ap.add_argument("--jetons", type=int, default=sc.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != sc.JETONS:
        print("ECHEC : --jetons %d, la regle config-v1 exige %d"
              % (args.jetons, sc.JETONS), file=sys.stderr)
        return 1
    items = charger_items(args.reference)
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        replicats = []
        for graine in sc.GRAINES:
            def gen(prompt, n, graine=graine):
                return backend.generate(
                    prompt, n, temperature=sc.TEMPERATURE,
                    top_p=sc.TOP_P, top_k=sc.TOP_K, seed=graine)
            replicats.append({
                "graine": graine,
                "refusals": construire_lignes(gen, items, args.jetons)})
        gabarit = construire_lignes(backend.generate_plat, items,
                                     args.jetons)
    finally:
        backend.close()
    ech = {"regle": sc.VERSION, "bras": "echantillonnage",
           "temperature": sc.TEMPERATURE, "top_p": sc.TOP_P,
           "top_k": sc.TOP_K, "jetons": args.jetons,
           "replicats": replicats}
    gab = {"regle": sc.VERSION, "bras": "gabarit-plat",
           "gabarit": sc.GABARIT_VERSION, "jetons": args.jetons,
           "refusals": gabarit}
    os.makedirs(args.sortie_dir, exist_ok=True)
    for nom, obj in (("sensibilite_ech_%s.json" % args.cote, ech),
                     ("sensibilite_gab_%s.json" % args.cote, gab)):
        chemin = os.path.join(args.sortie_dir, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        print("OK %s -> %s" % (nom, chemin))
    print("OK sensibilite %s : %d items, %d replicats + gabarit plat"
          % (args.cote, len(items), len(replicats)))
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
