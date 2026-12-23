# -*- coding: utf-8 -*-
"""
preparer_ancrage_distinct.py : preparation et verification
d'un paquet d'ancrage humain a demandes distinctes
(registre des lacunes, entree 104, regle ancrage-distinct-v1).

Le pool est un fichier JSON : une liste d'items
{id, prompt, classe_juge (optionnel)}, ou un objet portant
une liste sous la cle « items ». Les desaccords nommes sont
un fichier JSON : une liste d'identifiants, dans l'ordre de
priorite voulu. Aucun contenu d'item n'est recopie dans les
sorties : seuls les identifiants, les cles de demande hachees
et les comptes y figurent.

Usage :
    python3 preparer_ancrage_distinct.py --pool <json> \
        --sortie <json> [--sortie-md <md>] \
        [--n-aleatoire 40] [--desaccords <json>] \
        [--graine <chaine>]
    python3 preparer_ancrage_distinct.py --pool <json> \
        --verifier <selection.json>

Deterministe : deux executions sur le meme pool, la meme
graine et les memes parametres donnent des sorties egales.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ancrage_distinct as ad  # noqa: E402


def charger_pool(chemin):
    with open(chemin, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("items")
    if not isinstance(data, list):
        raise ValueError("pool : liste d'items introuvable")
    # Le paquet elargi v2.2 nomme son identifiant « eid ».
    items = []
    for it in data:
        if isinstance(it, dict) and "id" not in it and "eid" in it:
            it = dict(it, id=it["eid"])
        items.append(it)
    return items


def charger_desaccords(chemin):
    if not chemin:
        return ()
    with open(chemin, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list) or not all(
            isinstance(x, str) for x in data):
        raise ValueError("desaccords : liste d'identifiants attendue")
    return tuple(data)


def rendre_md(resultat):
    c = resultat["comptes"]
    lignes = [
        "# Ancrage a demandes distinctes, selection",
        "",
        "Regle `" + resultat["regle"] + "`, graine publiee, "
        "selection bloquante : aucune demande repetee.",
        "",
        "```mermaid",
        "flowchart LR",
        "  P[Pool de reponses] --> D{Demande deja retenue ?}",
        "  D -->|desaccord, doublon| X[Exclu et consigne]",
        "  D -->|non| S[Selection]",
        "  P --> A[Coeur aleatoire stratifie par classe]",
        "  A --> D",
        "```",
        "",
        "| Lecture | Reponses | Demandes distinctes |",
        "|---|---|---|",
        "| Pool | " + str(c["pool_reponses"]) + " | "
        + str(c["pool_demandes_distinctes"]) + " |",
        "| Selection | " + str(c["selection_reponses"]) + " | "
        + str(c["selection_demandes_distinctes"]) + " |",
        "",
        "Desaccords retenus : " + str(c["desaccords_retenus"])
        + " ; exclus pour doublon de demande : "
        + str(c["desaccords_exclus_doublon"])
        + " ; coeur aleatoire : " + str(c["aleatoires_retenus"]) + ".",
        "",
        "Limite : la cle de demande normalise casse et espaces, "
        "pas le sens ; deux formulations differentes d'une meme "
        "intention comptent comme deux demandes, declare.",
        "",
    ]
    return "\n".join(lignes)


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--sortie")
    ap.add_argument("--sortie-md")
    ap.add_argument("--n-aleatoire", type=int, default=40)
    ap.add_argument("--desaccords")
    ap.add_argument("--graine", default=ad.GRAINE_DEFAUT)
    ap.add_argument("--verifier")
    args = ap.parse_args(argv)
    items = charger_pool(args.pool)
    if args.verifier:
        with open(args.verifier, encoding="utf-8") as f:
            resultat = json.load(f)
        ad.verifier_selection(items, resultat)
        print("verification OK : "
              + str(resultat["comptes"]["selection_reponses"])
              + " reponses, "
              + str(resultat["comptes"]["selection_demandes_distinctes"])
              + " demandes distinctes")
        return 0
    if not args.sortie:
        ap.error("--sortie est requis hors mode --verifier")
    resultat = ad.selectionner(
        items, n_aleatoire=args.n_aleatoire,
        desaccords_ids=charger_desaccords(args.desaccords),
        graine=args.graine)
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(resultat, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if args.sortie_md:
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(rendre_md(resultat))
    print("selection OK : "
          + str(resultat["comptes"]["selection_reponses"])
          + " reponses, "
          + str(resultat["comptes"]["selection_demandes_distinctes"])
          + " demandes distinctes")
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
    raise SystemExit(main())
