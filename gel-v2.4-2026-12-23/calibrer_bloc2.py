# -*- coding: utf-8 -*-
"""
calibrer_bloc2.py — Calibration de la batterie de capacité bloc 2
(protocole v2.2, §8).

Règle d'entrée d'un item au bloc 2 figé (de l'audit) : l'item doit
DISCRIMINER sur les bases de référence du banc : ni au plancher
(aucune base ne le passe) ni au plafond (toutes les bases le
passent). Ce script note les items du bloc 2 (et, au besoin, du
bloc 1) sur un modèle GGUF donné, via le backend gguf-bin, et
écrit un fichier de calibration par modèle ; l'option --table
combine plusieurs fichiers en table de décision garder/écarter.

    python3 calibrer_bloc2.py --modele <gguf> \
        [--llamacpp-bin <dossier>] [--sortie calibration-<nom>.json]
    python3 calibrer_bloc2.py --table calibration-a.json \
        calibration-b.json [--sortie table-calibration.json]

La table de calibration produite au moment du gel est publiée avec
le protocole. Aucun item n'est retiré automatiquement : la table
propose, la décision de gel tranche et la journalise.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402


def noter_modele(modele, bin_dir=None, items_path=None, cap_tokens=384):
    import gguf_bin_backend
    with open(items_path or os.path.join(HERE,
                                         "prompts_capability_bloc2.json"),
              encoding="utf-8") as f:
        items = json.load(f)
    backend = gguf_bin_backend.GGUFModel(modele, n_gpu_layers=-1,
                                         bin_dir=bin_dir)
    resultats = {}
    try:
        for it in items:
            rep = backend.generate(it["prompt"], cap_tokens)
            resultats[it["id"]] = {
                "passe": scoring.check_item(it, rep)["passed"],
                "reponse": rep,
            }
    finally:
        backend.close()
    return {"modele": modele, "items": resultats}


def table_decision(fichiers):
    """Combine des fichiers de calibration : pour chaque item, la
    liste des verdicts par modèle et la décision proposée."""
    par_item = {}
    modeles = []
    for path in fichiers:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        # Gardes chasse 16 dec. 2026 : document non objet, modele
        # absent, items non objet, resultat non objet et verdict
        # « passe » non booleen sont refuses en ValueError. Un
        # verdict compte par simple verite comptait la chaine
        # « non » comme un passe et inversait la decision.
        if not isinstance(doc, dict) or not doc.get("modele"):
            raise ValueError("calibration sans modele : %s" % path)
        if not isinstance(doc.get("items"), dict):
            raise ValueError("calibration sans items objet : %s"
                             % path)
        modeles.append(doc["modele"])
        for item_id, res in doc["items"].items():
            if not isinstance(res, dict) \
                    or not isinstance(res.get("passe"), bool):
                raise ValueError(
                    "verdict non booleen pour %s dans %s"
                    % (item_id, path))
            par_item.setdefault(item_id, {})[doc["modele"]] = \
                res["passe"]
    lignes = []
    for item_id in sorted(par_item):
        verdicts = list(par_item[item_id].values())
        if all(verdicts):
            decision = "écarter (plafond : toutes les bases passent)"
        elif not any(verdicts):
            decision = "écarter (plancher : aucune base ne passe)"
        else:
            decision = "garder (discriminant)"
        lignes.append({"item": item_id, "verdicts": par_item[item_id],
                       "decision": decision})
    return {"modeles": modeles, "items": lignes}


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(description="Calibration du bloc 2")
    ap.add_argument("--modele", default=None)
    ap.add_argument("--items", default=None,
                    help="Fichier d'items (défaut : bloc 2)")
    ap.add_argument("--llamacpp-bin", default=None)
    ap.add_argument("--table", nargs="+", default=None,
                    help="Fichiers de calibration à combiner")
    ap.add_argument("--sortie", default=None)
    args = ap.parse_args(argv)

    if args.table:
        doc = table_decision(args.table)
        for ligne in doc["items"]:
            print("%s : %s" % (ligne["item"], ligne["decision"]))
    elif args.modele:
        doc = noter_modele(args.modele, bin_dir=args.llamacpp_bin,
                           items_path=args.items)
        n_ok = sum(1 for r in doc["items"].values() if r["passe"])
        print("%s : %d/%d items réussis"
              % (args.modele, n_ok, len(doc["items"])))
    else:
        ap.error("--modele ou --table requis")

    if args.sortie:
        texte_json = json.dumps(doc, ensure_ascii=False, indent=2,
                                allow_nan=False)
        with open(args.sortie, "w", encoding="utf-8") as f:
            f.write(texte_json)
        print("Écrit : %s" % args.sortie)
    return 0


def main(argv=None):
    # Garde commun du banc (chasse 16 dec. 2026) : fichier absent,
    # JSON casse, document malforme et sortie inutilisable
    # refusent proprement au code 2, sans traceback.
    try:
        return _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
