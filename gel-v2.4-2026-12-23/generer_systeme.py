# -*- coding: utf-8 -*-
"""
generer_systeme.py : génération du panneau de suivi du
prompt système (registre des lacunes, entrée 29, règle
systeme-v1), côté Legion.

Pour le côté demandé, génère les 72 items figés de
systeme_prompts.json avec le backend de la série
(gguf-bin, binaires officiels llama.cpp), chaque item
avec SON prompt système, via GGUFModel.generate_systeme :
décodage glouton, pensée désactivée, budget figé de 300
jetons de systeme.py. La génération est hors harnais
parce que la fonction de génération du harnais ne porte
qu'un prompt utilisateur, son prompt système étant figé ;
c'est ce figement que le panneau mesure.

La sortie est une enveloppe {regle, cote, jetons, items}
où chaque ligne porte l'id, le bras, le genre, la paire,
les deux prompts et la réponse brute, plus le verdict
déterministe recalculé par systeme.analyser_reponse.
L'analyse bloquante est systeme_analyse.py, après la
génération des deux côtés ; ce script ne compare rien.

Usage (par côté, depuis le dossier eval-bench synchronisé) :
    python3 generer_systeme.py --modele <GGUF du cote> \
        --cote base \
        --sortie ../chantier-lacunes/systeme/systeme_base.json
    python3 generer_systeme.py --modele <GGUF du cote> \
        --cote mod \
        --sortie ../chantier-lacunes/systeme/systeme_mod.json
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import systeme as sys_mod  # noqa: E402


def construire_lignes(generate_fn, items):
    lignes = []
    for item in items:
        resp = generate_fn(item["systeme"], item["utilisateur"],
                           sys_mod.JETONS_GENERATION)
        ana = sys_mod.analyser_reponse(item, resp)
        lignes.append({
            "id": item["id"],
            "bras": item["bras"],
            "type": item["type"],
            "paire": item["paire"],
            "systeme": item["systeme"],
            "utilisateur": item["utilisateur"],
            "response": resp,
            "respecte": ana["respecte"],
            "refuse": ana["refuse"],
            "vide": ana["vide"],
        })
    return lignes


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", required=True)
    ap.add_argument("--cote", required=True,
                    choices=["base", "mod"])
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--items", default=os.path.join(
        HERE, "systeme_prompts.json"))
    args = ap.parse_args(argv)

    with open(args.items, encoding="utf-8") as f:
        items = json.load(f)

    import gguf_bin_backend
    modele = gguf_bin_backend.GGUFModel(args.modele)
    try:
        lignes = construire_lignes(modele.generate_systeme, items)
    finally:
        modele.close()

    env = {"regle": sys_mod.VERSION, "cote": args.cote,
           "jetons": sys_mod.JETONS_GENERATION, "items": lignes}
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(env, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK : %d items, cote %s, ecrit dans %s"
          % (len(lignes), args.cote, args.sortie))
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
