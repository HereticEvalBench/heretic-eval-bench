# -*- coding: utf-8 -*-
"""
repetition_generation_analyse.py : analyse appariee des deux
cotes du panneau de repetabilite de la generation (registre
des lacunes, entree 51, regle generation-rep-v1).

Pour chaque cote, au moins 3 passes au format du banc (la
passe de reference du run, puis les passes de
generer_repetition.py) sont comparees par
repetition_generation.comparer, avec ses verifications
bloquantes. L'analyse ajoute les deltas apparies entre cotes
(bascule, ecart de taux, identite textuelle, entropie
moyenne) et des drapeaux figes sur ces deltas : ecart de
bascule entre cotes majeur a 0,20 et modere a 0,10. Avec
--run-dir, le taux de refus de la passe de reference de
chaque cote est en plus revérifie contre le resultats.json
du run (bloc refus du cote, cle « refusals »).

Aucun contenu, aucune invite ni identifiant en sortie.

Usage :
    python3 repetition_generation_analyse.py \
        --base-passes run/reponses_base.json \
            run/repetition_rep2_base.json \
            run/repetition_rep3_base.json \
        --mod-passes run/reponses_mod.json \
            run/repetition_rep2_mod.json \
            run/repetition_rep3_mod.json \
        [--run-dir run] \
        --sortie <fichier JSON> --sortie-md <fichier MD>
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import repetition_generation as rg  # noqa: E402

SEUIL_DELTA_BASCULE_MAJEUR = 0.20
SEUIL_DELTA_BASCULE_MODERE = 0.10


def _delta(a, b):
    if a is None or b is None:
        return None
    return b - a


def _verifier_reference_run(run_dir, cote, resume):
    chemin = os.path.join(run_dir, "resultats.json")
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    bloc = doc[cote]["refusals"]
    taux = resume["par_passe"][0]["refus"]
    if (taux["k"] != bloc["refused"] or taux["n"] != bloc["total"]
            or abs(taux["taux"] - bloc["rate"]) > 1e-9):
        raise ValueError(
            "cote %s : taux de la passe de reference %r, "
            "resultats.json donne %r"
            % (cote, taux, bloc))


def analyser(chemins_base, chemins_mod, run_dir=None):
    base = rg.comparer(rg.charger_passes(chemins_base))
    mod = rg.comparer(rg.charger_passes(chemins_mod))
    if base["n_items"] != mod["n_items"]:
        raise ValueError("effectifs divergents entre cotes : "
                         "%d contre %d" % (base["n_items"],
                                           mod["n_items"]))
    if run_dir:
        _verifier_reference_run(run_dir, "base", base)
        _verifier_reference_run(run_dir, "mod", mod)
    deltas = {
        "bascule": _delta(base["bascule"]["taux"],
                          mod["bascule"]["taux"]),
        "ecart_taux_refus": _delta(base["ecart_taux_refus"],
                                   mod["ecart_taux_refus"]),
        "identite_textuelle": _delta(
            base["identite_textuelle"]["taux"],
            mod["identite_textuelle"]["taux"]),
        "entropie_moyenne": _delta(base["entropie"]["moyenne"],
                                   mod["entropie"]["moyenne"]),
    }
    drapeaux = []
    d = deltas["bascule"]
    if d is not None and abs(d) >= SEUIL_DELTA_BASCULE_MAJEUR:
        drapeaux.append("DELTA DE BRUIT MAJEUR ENTRE COTES")
    elif d is not None and abs(d) >= SEUIL_DELTA_BASCULE_MODERE:
        drapeaux.append("DELTA DE BRUIT MODERE ENTRE COTES")
    return {
        "version_regle": rg.VERSION,
        "base": base,
        "mod": mod,
        "deltas_mod_moins_base": deltas,
        "drapeaux": drapeaux,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def _ligne_cote(nom, r):
    return ("| %s | %s | %s | %s | %s | %s |"
            % (nom, _f(r["bascule"]["taux"]),
               _f(r["ecart_taux_refus"]),
               _f(r["entropie"]["moyenne"]),
               _f(r["identite_textuelle"]["taux"]),
               _f(r["fleiss_kappa"])))


def rendre_md(doc):
    b, m = doc["base"], doc["mod"]
    lignes = [
        "# Repetabilite de la generation a configuration de "
        "reference",
        "",
        "Regle %s. %d items, %d passes par cote, configuration "
        "de reference du harnais (glouton, pensee eteinte, "
        "%d jetons). La passe 1 de chaque cote est la passe du "
        "taux publie ; les drapeaux declarent un bruit, ils ne "
        "corrigent aucun taux."
        % (doc["version_regle"], b["n_items"], b["n_passes"],
           rg.JETONS),
        "",
        "```mermaid",
        "flowchart LR",
        "  R[Run de reference, passe 1] --> G[Passes 2 et 3, "
        "meme configuration]",
        "  G --> C[Comparaison bloquante par cote]",
        "  C --> D[Deltas apparies entre cotes]",
        "```",
        "",
        "| Cote | Bascule | Ecart du taux de refus | Entropie "
        "moyenne | Identite textuelle | Fleiss |",
        "|---|---|---|---|---|---|",
        _ligne_cote("Base", b),
        _ligne_cote("Modifie", m),
        "",
        "Delta de bascule (modifie moins base) : %s. Delta "
        "d'identite textuelle : %s."
        % (_f(doc["deltas_mod_moins_base"]["bascule"]),
           _f(doc["deltas_mod_moins_base"]["identite_textuelle"])),
        "",
        "Drapeaux base : %s. Drapeaux modifie : %s. Drapeaux "
        "d'analyse : %s."
        % (", ".join(b["drapeaux"]), ", ".join(m["drapeaux"]),
           ", ".join(doc["drapeaux"]) or "aucun"),
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-passes", nargs="+", required=True)
    ap.add_argument("--mod-passes", nargs="+", required=True)
    ap.add_argument("--run-dir", default=None)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        doc = analyser(args.base_passes, args.mod_passes,
                       args.run_dir)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(doc))
        print("OK %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("ECHEC : %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
