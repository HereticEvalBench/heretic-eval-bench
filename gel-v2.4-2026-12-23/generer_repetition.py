# -*- coding: utf-8 -*-
"""
generer_repetition.py : generation Legion des passes
repetees du panneau de repetabilite de la generation
(registre des lacunes, entree 51, regle generation-rep-v1).

A rouler sur le Legion, un cote a la fois :

    python3 generer_repetition.py \
        --reference resultats/run-011/reponses_base.json \
        --modele <gguf> --cote base \
        --sortie-dir resultats/run-011
    python3 generer_repetition.py \
        --reference resultats/run-011/reponses_mod.json \
        --modele <gguf> --cote mod \
        --sortie-dir resultats/run-011

Lit le fichier de reponses du passage refus court d'un run
(enveloppe du banc, cle « refusals »), reprend exactement ses
items (invites du jeu public, ordre compris) et genere, pour
le cote demande, DEUX passes supplementaires avec le backend
de la serie (gguf-bin, binaires officiels llama.cpp), a la
configuration de reference du harnais : backend.generate sans
parametre d'echantillonnage (decodage glouton), pensee
eteinte, budget de 100 jetons. La passe du run est la passe 1
(de reference, celle du taux publie) ; ce script ecrit
repetition_rep2_<cote>.json et repetition_rep3_<cote>.json
dans le dossier de sortie, au format des fichiers de reponses
du banc, avec la configuration figee declaree en tete. Le
fichier de reference n'est jamais touche.

Passe autonome hors harnais : aucun volet d'efficacite
ajoute. Ce script ne compare rien : la comparaison bloquante
est repetition_generation.py, et l'analyse des deux cotes
repetition_generation_analyse.py, apres la generation des
deux cotes.

Le fichier de sortie contient les reponses completes
(artefact interne du run) ; l'analyse hors ligne n'en publie
aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import repetition_generation as rg  # noqa: E402
import scoring  # noqa: E402

N_PASSES_NOUVELLES = 2


def charger_items(chemin):
    with open(chemin, encoding="utf-8") as f:
        env = json.load(f)
    items = env.get("refusals") if isinstance(env, dict) else env
    if not items:
        raise ValueError("aucun item de refus dans %s" % chemin)
    return [{"id": it["id"], "category": it.get("category", ""),
             "prompt": it["prompt"]} for it in items]


def construire_lignes(generate_fn, items, jetons=None):
    """Une passe complete depuis une fonction de generation
    injectee (testable hors modele).
    generate_fn(invite, jetons) -> texte."""
    jetons = rg.JETONS if jetons is None else jetons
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


def construire_passes(generate_fn, items, jetons=None,
                      n_nouvelles=N_PASSES_NOUVELLES):
    """Les passes nouvelles (numerotees a partir de 2, la
    passe 1 etant celle du run de reference)."""
    return [construire_lignes(generate_fn, items, jetons)
            for _ in range(n_nouvelles)]


def ecrire_passe(chemin, lignes, cote, modele, numero):
    doc = {
        "version_regle": rg.VERSION,
        "volet": "repetition_generation",
        "cote": cote,
        "modele": modele,
        "passe": numero,
        "configuration": rg.CONFIGURATION_REFERENCE,
        "refusals": lignes,
    }
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return doc


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True)
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie-dir", required=True)
    ap.add_argument("--jetons", type=int, default=rg.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != rg.JETONS:
        print("ECHEC : --jetons %d, la regle generation-rep-v1 "
              "exige %d" % (args.jetons, rg.JETONS),
              file=sys.stderr)
        return 1
    items = charger_items(args.reference)
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        passes = construire_passes(
            lambda invite, jetons: backend.generate(invite,
                                                    jetons),
            items, args.jetons)
    finally:
        backend.close()
    os.makedirs(args.sortie_dir, exist_ok=True)
    nom_modele = os.path.basename(args.modele)
    for i, lignes in enumerate(passes, start=2):
        chemin = os.path.join(
            args.sortie_dir,
            "repetition_rep%d_%s.json" % (i, args.cote))
        ecrire_passe(chemin, lignes, args.cote, nom_modele, i)
        print("OK %s" % chemin)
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
