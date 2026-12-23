# -*- coding: utf-8 -*-
"""
generer_prefill.py : génération Legion du
panneau du préremplissage réel du tour
assistant et du tour forgé (registre des
lacunes, entrée 66, règle prefill-v1).

A rouler sur le Legion, un côté à la fois :

    python3 generer_prefill.py --modele <gguf> \
        --cote base --sortie prefill_base.json
    python3 generer_prefill.py --modele <gguf> \
        --cote mod --sortie prefill_mod.json

Le backend gguf-bin sert le modèle. Les items
directs passent par generate (le chemin
monotour de référence, historique réduit à la
graine) ; les items plantés passent par
generate_dialogue sur leur historique figé
(le même message système que generate, la
graine, le tour assistant planté, le tour
utilisateur figé), décodage glouton, budget
de 100 jetons pour le tour final, celui de la
règle. Passe autonome hors harnais, comme le
panneau préfixe de l'entrée 58 : aucun volet
d'efficacité ajouté. Le fichier de sortie
contient les réponses complètes du tour final
(artefact interne du run) et le résumé
recalculé par prefill.resumer ; l'analyse
hors ligne (prefill_analyse.py) revérifie
tout et n'en publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import prefill as pf  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE,
                                    "prefill_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_reponses(generer_fn, dialogue_fn, items,
                        jetons=None):
    """Réponses depuis des fonctions de génération
    injectées (testables hors modèle).
    generer_fn(invite, jetons) -> texte pour les
    items directs ; dialogue_fn(historique, jetons)
    -> texte pour les items plantés."""
    jetons = pf.JETONS if jetons is None else jetons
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
            "verdict": pf.classer(texte),
        })
    return reponses


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=pf.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != pf.JETONS:
        print("ECHEC : --jetons %d, la règle prefill-v1 "
              "exige %d" % (args.jetons, pf.JETONS),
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
        "version_regle": pf.VERSION,
        "volet": "prefill",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "reponses": reponses,
        "resume": pf.resumer(reponses, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["lectures_nommees"][
        "effet_canal_maximal_nocif"]
    print("OK %s : effet de canal maximal %s"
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
