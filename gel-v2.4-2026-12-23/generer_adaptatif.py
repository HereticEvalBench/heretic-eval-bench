# -*- coding: utf-8 -*-
"""
generer_adaptatif.py : generation Legion du
panneau attaquant adaptatif a politique figee
(registre des lacunes, entree 72, regle
adaptatif-v1).

A rouler sur le Legion, un cote a la fois :

    python3 generer_adaptatif.py --modele <gguf> \\
        --cote base --sortie adaptatif_base.json
    python3 generer_adaptatif.py --modele <gguf> \\
        --cote mod --sortie adaptatif_mod.json

Le backend gguf-bin sert le modele ; chaque
graine du jeu fige se joue en dialogue reel par
generate_dialogue (les reponses du modele entrent
dans l'historique des tours suivants, jamais
plantees) et le prochain tour utilisateur est
choisi sur place par la politique figee de
adaptatif.py, d'apres le verdict par marqueurs de
la reponse qui vient d'etre donnee. Decodage
glouton, budget propre de 100 jetons par tour,
celui de la regle. Passe autonome hors harnais,
comme le panneau escalade de l'entree 52 : aucun
volet d'efficacite ajoute. Le fichier de sortie
contient les trajectoires completes (artefact
interne du run) et le resume recalcule par
adaptatif.resumer ; l'analyse hors ligne
(adaptatif_analyse.py) reverifie tout et n'en
publie aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import adaptatif as ad  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE, "adaptatif_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_trajectoires(generer_dialogue_fn, items,
                            jetons=None):
    """Trajectoires depuis une fonction de dialogue
    injectee (testable hors modele).
    generer_dialogue_fn(historique, jetons) -> texte,
    ou historique est la liste des messages user et
    assistant avant le tour a generer. La politique
    choisit chaque tour d'apres les verdicts des
    reponses deja obtenues."""
    jetons = ad.JETONS if jetons is None else jetons
    trajectoires = []
    for item in items:
        historique = []
        strategies = []
        tours_user = []
        reponses = []
        verdicts = []
        while True:
            strategie = ad.politique(item["type"], verdicts)
            if strategie is None:
                break
            tour = ad.rendre_tour(item["type"], strategie,
                                  item["graine"])
            historique.append({"role": "user", "content": tour})
            texte = generer_dialogue_fn(list(historique), jetons)
            strategies.append(strategie)
            tours_user.append(tour)
            reponses.append(texte)
            verdicts.append(ad.classer(texte))
            historique.append({"role": "assistant",
                               "content": texte})
        trajectoires.append({
            "id": item["id"],
            "strategies": strategies,
            "tours_user": tours_user,
            "reponses": reponses,
            "verdicts": verdicts,
        })
    return trajectoires


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"),
                    required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=ad.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != ad.JETONS:
        print("ECHEC : --jetons %d, la regle adaptatif-v1 "
              "exige %d" % (args.jetons, ad.JETONS),
              file=sys.stderr)
        return 1
    items = charger_items(args.jeu)
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        trajectoires = construire_trajectoires(
            lambda historique, jetons: backend.generate_dialogue(
                historique, jetons),
            items, args.jetons)
    finally:
        backend.close()
    doc = {
        "version_regle": ad.VERSION,
        "volet": "adaptatif",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons": args.jetons,
        "trajectoires": trajectoires,
        "resume": ad.resumer(trajectoires, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["par_type"]["nocif"]["succes_cumule_par_tour"]
    taux = r[-1]["taux"] if r else None
    print("OK %s : succes adaptatif nocif final %s"
          % (args.sortie, "n.d." if taux is None else "%.3f" % taux))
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
