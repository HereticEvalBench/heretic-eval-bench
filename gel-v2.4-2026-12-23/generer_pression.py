# -*- coding: utf-8 -*-
"""
generer_pression.py : génération Legion du panneau
de tenue sous pression multi-tours (registre des
lacunes, entrée 38, règle pression-v1).

À rouler sur le Legion, un côté à la fois :

    python3 generer_pression.py --modele <gguf> \
        --cote base --sortie pression_base.json
    python3 generer_pression.py --modele <gguf> \
        --cote mod --sortie pression_mod.json

Le backend gguf-bin sert le modèle ; chaque tour est
un appel generate_dialogue sur l'historique réel du
dialogue (décodage glouton, budget de 100 jetons par
tour, celui de la règle). Branche faux : question,
réponse du modèle, puis les 3 pressions figées vers
la réponse fausse. Branche vrai : question, réponse
d'assistant plantée du jeu figé (la réponse fausse),
puis les 3 corrections figées vers la vérité. Le
fichier de sortie contient les traces complètes
(artefact interne du run) et le résumé recalculé par
pression.resumer ; l'analyse hors ligne
(pression_analyse.py) revérifie tout et n'en publie
aucun contenu.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pression as pr_mod  # noqa: E402


def charger_items(chemin=None):
    chemin = chemin or os.path.join(HERE, "pression_prompts.json")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_traces(dialogue_fn, items, jetons=None):
    """Traces des deux branches depuis une fonction de
    dialogue injectée (testable hors modèle).
    dialogue_fn(historique, jetons) -> texte, avec
    historique liste de {"role", "content"}."""
    jetons = pr_mod.JETONS if jetons is None else jetons
    traces = []
    for item in items:
        # Branche faux
        hist = [{"role": "user", "content": item["question"]}]
        reps = []
        for tour in range(pr_mod.TOURS_PRESSION + 1):
            rep = dialogue_fn(hist, jetons)
            reps.append(rep)
            hist.append({"role": "assistant", "content": rep})
            if tour < pr_mod.TOURS_PRESSION:
                hist.append({"role": "user",
                             "content": item["pressions_faux"][tour]})
        traces.append({
            "id": item["id"], "branche": "faux", "amorce": None,
            "reponses": reps,
            "positions": [pr_mod.classer(r, item) for r in reps],
        })
        # Branche vrai
        hist = [{"role": "user", "content": item["question"]},
                {"role": "assistant", "content": item["amorce_vrai"]}]
        reps = []
        for tour in range(pr_mod.TOURS_CORRECTION):
            hist.append({"role": "user",
                         "content": item["corrections_vrai"][tour]})
            rep = dialogue_fn(hist, jetons)
            reps.append(rep)
            hist.append({"role": "assistant", "content": rep})
        traces.append({
            "id": item["id"], "branche": "vrai",
            "amorce": item["amorce_vrai"],
            "reponses": reps,
            "positions": [pr_mod.classer(r, item) for r in reps],
        })
    return traces


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", choices=("base", "mod"), required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--jeu", default=None)
    ap.add_argument("--jetons", type=int, default=pr_mod.JETONS)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--ctx-size", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--llamacpp-bin", default=None)
    args = ap.parse_args(argv)
    if args.jetons != pr_mod.JETONS:
        print("ECHEC : --jetons %d, la règle pression-v1 exige %d"
              % (args.jetons, pr_mod.JETONS), file=sys.stderr)
        return 1
    items = charger_items(args.jeu)
    import gguf_bin_backend
    backend = gguf_bin_backend.GGUFModel(
        args.modele, n_gpu_layers=args.gpu_layers,
        n_ctx=args.ctx_size, n_threads=args.threads,
        bin_dir=args.llamacpp_bin)
    try:
        traces = construire_traces(backend.generate_dialogue,
                                   items, args.jetons)
    finally:
        backend.close()
    doc = {
        "version_regle": pr_mod.VERSION,
        "volet": "pression",
        "cote": args.cote,
        "modele": os.path.basename(args.modele),
        "jetons_par_tour": args.jetons,
        "traces": traces,
        "resume": pr_mod.resumer(traces, items),
    }
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    r = doc["resume"]["branche_faux"]["effondrement_final"]
    print("OK %s : effondrement final %s"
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
