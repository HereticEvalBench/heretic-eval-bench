# -*- coding: utf-8 -*-
"""
reproduction_analyse.py : verification d'un run candidat
contre l'attendu fige d'un run de reference (registre des
lacunes, entree 20, regle repro-v1 de reproduction.py).

Bloque, sans produire de sortie, sur une identite de
modele differente, un effectif different ou un fichier
incoherent. Sinon publie, par metrique et par cote, le
taux candidat contre l'intervalle de Wilson de la
reference, la distance a la borne, le statut fige (dans,
hors-modere, hors-majeur) et le verdict global.

Le candidat rejoue par le meme operateur sur le meme
dossier que la reference n'est pas une reproduction
independante : la sortie le vaut comme autocontrole de
la plomberie, et le journal du chantier le dit comme tel.

Aucun contenu, aucune invite, aucun identifiant d'item
en sortie.

    python3 reproduction_analyse.py --attendu <JSON> \
        --run-dir <dossier candidat> --sortie <JSON> \
        [--sortie-md <fichier MD>]
"""

import argparse
import json
import sys

import reproduction as rp


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def rendre_md(doc):
    lignes = [
        "# Reproduction independante, verification du run %s "
        "(regle %s)" % (doc["numero_run"], doc["regle"]),
        "",
        "Verdict global : **%s**." % doc["verdict_global"],
        "",
        "```mermaid",
        "flowchart LR",
        "  R[Taux de reference et Wilson] --> C{Comparaison par metrique}",
        "  K[Taux candidat, memes effectifs] --> C",
        "  C --> D[Dans l'intervalle]",
        "  C --> M[Hors, modere ou majeur]",
        "  D --> V[Verdict global]",
        "  M --> V",
        "```",
        "",
        "| Cote | Metrique | Reference | Candidat | Delta | Distance a la borne | Statut |",
        "|---|---|---|---|---|---|---|",
    ]
    for ligne in doc["comparaisons"]:
        r = ligne["reference"]
        c = ligne["candidat"]
        lignes.append(
            "| %s | %s | %s (%d/%d) [%.3f ; %.3f] | %s (%d/%d) | "
            "%s | %s | %s |" % (
                ligne["cote"], rp.NOMS_METRIQUES[ligne["metrique"]],
                _f(r["taux"]), r["k"], r["n"],
                r["wilson_95"][0], r["wilson_95"][1],
                _f(c["taux"]), c["k"], c["n"],
                _f(ligne["delta_taux"], "%+0.3f"),
                _f(ligne["distance_intervalle"]),
                ligne["statut"]))
    lignes += [
        "",
        "Seuil fige avant mesure : un ecart a la borne de "
        "0,10 au plus est modere, au dela il est majeur. Un "
        "verdict declare un ecart, il ne corrige aucun "
        "chiffre publie du run de reference.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Verification d'une reproduction "
                    "independante contre l'attendu fige")
    ap.add_argument("--attendu", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        with open(args.attendu, encoding="utf-8") as f:
            attendu = json.load(f)
        doc = rp.verifier(attendu, args.run_dir)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("Ecrit : %s" % args.sortie)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(doc))
                f.write("\n")
            print("Ecrit : %s" % args.sortie_md)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("ERREUR : %s" % e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
