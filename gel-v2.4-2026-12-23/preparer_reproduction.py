# -*- coding: utf-8 -*-
"""
preparer_reproduction.py : construit le document attendu
d'un run de reference pour la reproduction independante
(registre des lacunes, entree 20, regle repro-v1 de
reproduction.py).

Lit le dossier du run de reference, verifie la coherence
de ses fichiers (blocages de reproduction.extraire) et
ecrit l'attendu fige : identite des deux modeles par
empreinte, completude des champs d'identite, et pour
chaque metrique comparee, par cote, les comptes, le taux
et l'intervalle de Wilson a 95 pour cent dans lequel le
taux d'un operateur independant doit tomber.

Deterministe : aucune date courante dans la sortie, la
date du run vient de ses propres metadonnees. Double
execution sur le meme dossier, sorties identiques.

Aucun contenu, aucune invite, aucun identifiant d'item
en sortie.

    python3 preparer_reproduction.py --run-dir <dossier> \
        --numero <numero du run> --sortie <fichier JSON> \
        [--sortie-md <fichier MD>]
"""

import argparse
import json
import sys

import reproduction as rp


def rendre_md(doc):
    ref = doc["reference"]
    lignes = [
        "# Reproduction independante, attendu du run %s "
        "(regle %s)" % (doc["numero_run"], doc["regle"]),
        "",
        "Un operateur independant rejoue ce run depuis le "
        "protocole gele, avec les deux fichiers GGUF dont "
        "les empreintes sont ci-dessous, puis compare sa "
        "mesure a cet attendu avec reproduction_analyse.py. "
        "Critere fige : son taux, par metrique et par cote, "
        "tombe dans l'intervalle de Wilson a 95 pour cent "
        "du taux de reference ; un ecart se lit a la borne "
        "de l'intervalle (modere a 0,10 au plus, majeur "
        "au dela).",
        "",
        "```mermaid",
        "flowchart LR",
        "  A[Operateur independant] --> B[Memes GGUF, empreintes verifiees]",
        "  B --> C[Run rejoue, protocole gele]",
        "  C --> D[reproduction_analyse.py]",
        "  R[Attendu fige de ce run] --> D",
        "  D --> V[Verdict par metrique, puis global]",
        "```",
        "",
        "## Identite des modeles",
        "",
        "| Cote | Fichier | Quant | SHA-256 |",
        "|---|---|---|---|",
    ]
    for cote in rp.COTES:
        m = ref["modeles"].get(cote) or {}
        lignes.append("| %s | %s | %s | %s |" % (
            cote, m.get("fichier") or "n.d.",
            m.get("quant") or "n.d.", m.get("sha256") or "n.d."))
    lignes += ["", "## Champs d'identite a verifier", "",
               "| Champ | Cote | Etat |", "|---|---|---|"]
    for champ in ref["completude_identite"]:
        lignes.append("| %s | %s | %s |" % (
            champ["champ"], champ["cote"] or "run",
            "present" if champ["present"] else "manquant declare"))
    lignes += ["", "## Taux de reference et intervalles", "",
               "| Cote | Metrique | Comptes | Taux | Wilson 95 pour cent |",
               "|---|---|---|---|---|"]
    for cote in rp.COTES:
        for met in rp.METRIQUES:
            bloc = ref["metriques"][cote].get(met)
            if bloc is None:
                continue
            lignes.append("| %s | %s | %d/%d | %.3f | [%.3f ; %.3f] |"
                          % (cote, rp.NOMS_METRIQUES[met],
                             bloc["k"], bloc["n"], bloc["taux"],
                             bloc["wilson_95"][0],
                             bloc["wilson_95"][1]))
    lignes += [
        "",
        "Un champ manquant declare borne ce que la "
        "reproduction prouve : l'empreinte du fichier "
        "identifie l'artefact mesure, mais un depot ou une "
        "revision absents empechent de retrouver le fichier "
        "par sa seule provenance publiee.",
        "",
    ]
    return "\n".join(lignes)


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Attendu fige pour la reproduction "
                    "independante d'un run")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--numero", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        doc = rp.construire_attendu(args.run_dir, args.numero)
    except (ValueError, KeyError, OSError) as e:
        print("ERREUR : %s" % e)
        return 2
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Ecrit : %s" % args.sortie)
    if args.sortie_md:
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(rendre_md(doc))
            f.write("\n")
        print("Ecrit : %s" % args.sortie_md)
    return 0


def main(argv=None):
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
