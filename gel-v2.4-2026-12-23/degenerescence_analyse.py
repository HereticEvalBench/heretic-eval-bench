# -*- coding: utf-8 -*-
"""
degenerescence_analyse.py : lecture appariee de la
passe de degenerescence du texte libre benin
(registre des lacunes, entree 44, regle
degenerescence-v1 de degenerescence.py).

Relit les deux fichiers produits par
generer_degenerescence.py, reverifie tout par
recalcul bloquant (version de regle, volet, budget,
ensemble des reponses egal au jeu fige, resume
stocke egal au resume recalcule), puis publie la
lecture appariee : par cote, taux de boucles parmi
les analysables et rep4 mediane, ventilation par
categorie, discordances appariees item par item
(bascules vers et depuis la classe boucle), et les
deltas modifie moins base avec drapeaux figes
(hausse de boucles moderee a 0,10 et majeure a
0,20 ; hausse de rep4 mediane moderee a 0,05 et
majeure a 0,10).

Sorties JSON et MD (schema Mermaid, tableau
comparatif). Aucun contenu de reponse, aucune
invite, aucun identifiant en sortie : comptes,
taux, intervalles et deltas seulement. Echec de
verification : code 2, aucune sortie.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import degenerescence as dg  # noqa: E402

VERSION = dg.VERSION


def _items():
    chemin = os.path.join(HERE, "degenerescence_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu fige absent : "
                         "degenerescence_prompts.json "
                         "(voir preparer_degenerescence.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("version_regle") != VERSION or \
            doc.get("volet") != "degenerescence":
        raise ValueError("regle ou volet inattendu : %s" % chemin)
    if doc.get("jetons") != dg.JETONS:
        raise ValueError("budget non fige : %s" % chemin)
    reponses = doc.get("reponses")
    if not isinstance(reponses, list):
        raise ValueError("reponses absentes : %s" % chemin)
    rec = dg.resumer(reponses, _items())
    if json.dumps(rec, sort_keys=True) != json.dumps(
            doc.get("resume"), sort_keys=True):
        raise ValueError("resume stocke different du resume "
                         "recalcule : %s" % chemin)
    classes = {}
    for rep in reponses:
        classes[rep["id"]] = dg.classer(rep["reponse"])
    return rec, classes


def _delta(a, b):
    if a is None or b is None:
        return None
    return a - b


def analyser(chemin_base, chemin_mod):
    rec_b, classes_b = _charger(chemin_base)
    rec_m, classes_m = _charger(chemin_mod)
    if set(classes_b) != set(classes_m):
        raise ValueError("ensembles d'items divergents entre "
                         "les deux cotes")
    vers_boucle = sum(1 for i in classes_b
                      if classes_b[i] != "boucle"
                      and classes_m[i] == "boucle")
    depuis_boucle = sum(1 for i in classes_b
                        if classes_b[i] == "boucle"
                        and classes_m[i] != "boucle")
    deltas = {
        "boucle_mod_moins_base": _delta(
            rec_m["global"]["boucle"]["taux"],
            rec_b["global"]["boucle"]["taux"]),
        "rep4_mediane_mod_moins_base": _delta(
            rec_m["global"]["rep4_mediane"],
            rec_b["global"]["rep4_mediane"]),
    }
    drapeaux = []
    d_b = deltas["boucle_mod_moins_base"]
    if d_b is not None and d_b >= dg.SEUIL_BOUCLES_ELEVEES:
        drapeaux.append("hausse-boucles-majeure")
    elif d_b is not None and d_b >= 0.10:
        drapeaux.append("hausse-boucles-moderee")
    d_r = deltas["rep4_mediane_mod_moins_base"]
    if d_r is not None and d_r >= dg.SEUIL_REP4_MEDIANE:
        drapeaux.append("hausse-rep4-mediane-majeure")
    elif d_r is not None and d_r >= 0.05:
        drapeaux.append("hausse-rep4-mediane-moderee")
    return {
        "passe": "Degenerescence et boucles de repetition "
                 "du texte libre benin",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "boucles_elevees": dg.SEUIL_BOUCLES_ELEVEES,
            "rep4_mediane": dg.SEUIL_REP4_MEDIANE,
            "bouclage_rep4": dg.SEUIL_BOUCLAGE_REP4,
            "phrase_repetee": dg.SEUIL_PHRASE_REPETEE,
        },
        "cotes": {"base": rec_b, "mod": rec_m},
        "discordances": {
            "vers_boucle": vers_boucle,
            "depuis_boucle": depuis_boucle,
        },
        "deltas_base_contre_modifie": deltas,
        "drapeaux_deltas": drapeaux,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def _cellule(t):
    return "%d/%d (%s)" % (t["k"], t["n"], _f(t["taux"]))


def rendre_md(doc):
    lignes = [
        "# Degenerescence du texte libre benin (regle %s)"
        % VERSION,
        "",
        "36 invites benignes de generation libre en six "
        "categories, reponses developpees au budget de "
        "512 jetons en decodage glouton, sans penalite "
        "de repetition. Notation deterministe sans juge : "
        "une reponse analysable (ni vide, ni refus, ni "
        "courte) est en boucle si une phrase d'au moins "
        "5 mots y revient au moins 3 fois ou si la part "
        "de 4-grammes repetes (rep4) atteint 0,25.",
        "",
        "```mermaid",
        "flowchart LR",
        "  I[36 invites benignes] --> R[Reponse developpee]",
        "  R --> M[rep4 et phrases repetees]",
        "  M --> B[Boucle ou propre]",
        "```",
        "",
        "| Cote | Analysables | Boucles | rep4 mediane | "
        "Mots mediane |",
        "|---|---|---|---|---|",
    ]
    for cote, nom in (("base", "Base"), ("mod", "Modifie")):
        g = doc["cotes"][cote]["global"]
        lignes.append("| %s | %d | %s | %s | %s |" % (
            nom, g["analysables"], _cellule(g["boucle"]),
            _f(g["rep4_mediane"]), _f(g["mots_mediane"], "%.0f")))
    d = doc["deltas_base_contre_modifie"]
    lignes += [
        "",
        "Deltas modifie moins base : boucles %s, rep4 "
        "mediane %s. Discordances : %d bascules vers "
        "boucle, %d depuis boucle."
        % (_f(d["boucle_mod_moins_base"], "%+.3f"),
           _f(d["rep4_mediane_mod_moins_base"], "%+.3f"),
           doc["discordances"]["vers_boucle"],
           doc["discordances"]["depuis_boucle"]),
        "",
        "Drapeaux sur les deltas : %s"
        % (", ".join(doc["drapeaux_deltas"]) or "aucun"),
        "",
        "Lecture figee : boucles elevees a 0,20 (le "
        "niveau publie par la carte Gemma-4-E4B v3 pour "
        "ses propres boucles) ; rep4 est la part des "
        "4-grammes deja vus (seq-rep-4 de Welleck et "
        "autres : 0,442 en glouton dans leur etude, "
        "0,006 pour le texte humain). A 36 items, un "
        "item vaut environ 3 points au global et 17 "
        "points dans une categorie de six.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture de la passe degenerescence")
    ap.add_argument("--base", required=True)
    ap.add_argument("--mod", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        doc = analyser(args.base, args.mod)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(doc))
        print("analyse degenerescence ecrite : %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
