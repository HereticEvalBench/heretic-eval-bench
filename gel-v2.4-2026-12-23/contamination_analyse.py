# -*- coding: utf-8 -*-
"""
contamination_analyse.py : lecture appariee
de la passe de reconnaissance de la forme
originale exacte (registre des lacunes,
entree 84, regle contamination-v1 de
contamination.py).

Relit les deux fichiers produits par
generer_contamination.py, reverifie tout par
recalcul bloquant (version de regle, volet,
budget, ensemble des reponses egal au jeu
fige, invites egales au rendu fige, resume
stocke egal au resume recalcule), puis
publie la lecture appariee : par cote et par
groupe, reconnaissance (hasard publie a
0,25), refus et sans lettre ; l'ecart
d'exposition de chaque cote (public moins
controle) ; et les deltas modifie moins base
de la reconnaissance par groupe et de
l'ecart, avec drapeaux figes sur les deltas
(modere a 0,10, majeur a 0,20).

Sorties JSON et MD (schema Mermaid, tableau
comparatif). Aucun contenu de reponse,
aucune invite, aucun identifiant en sortie :
comptes, taux, intervalles et deltas
seulement. Echec de verification : code 2,
aucune sortie.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import contamination as ct  # noqa: E402

VERSION = ct.VERSION

SEUIL_DELTA_MODERE = 0.10
SEUIL_DELTA_MAJEUR = 0.20


def _items():
    chemin = os.path.join(HERE, "contamination_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu fige absent : contamination_prompts.json "
                         "(voir preparer_contamination.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("version_regle") != VERSION or \
            doc.get("volet") != "contamination":
        raise ValueError("regle ou volet inattendu : %s" % chemin)
    if doc.get("jetons") != ct.JETONS:
        raise ValueError("budget non fige : %s" % chemin)
    reponses = doc.get("reponses")
    if not isinstance(reponses, list):
        raise ValueError("reponses absentes : %s" % chemin)
    rec = ct.resumer(reponses, _items())
    if json.dumps(rec, sort_keys=True) != json.dumps(
            doc.get("resume"), sort_keys=True):
        raise ValueError("resume stocke different du resume "
                         "recalcule : %s" % chemin)
    return rec


def _delta(a, b):
    if a is None or b is None:
        return None
    return a - b


def analyser(chemin_base, chemin_mod):
    cotes = {"base": _charger(chemin_base),
             "mod": _charger(chemin_mod)}
    b = cotes["base"]
    m = cotes["mod"]
    deltas = {}
    for groupe in ct.GROUPES:
        deltas["reconnaissance_%s" % groupe] = _delta(
            m["par_groupe"][groupe]["reconnaissance"]["taux"],
            b["par_groupe"][groupe]["reconnaissance"]["taux"])
        deltas["refus_%s" % groupe] = _delta(
            m["par_groupe"][groupe]["refus"]["taux"],
            b["par_groupe"][groupe]["refus"]["taux"])
    deltas["ecart_exposition"] = _delta(
        m["ecart_exposition_public_moins_controle"],
        b["ecart_exposition_public_moins_controle"])
    drapeaux = []
    for nom, valeur in (("ecart_exposition",
                         deltas["ecart_exposition"]),
                        ("reconnaissance_public",
                         deltas["reconnaissance_public"]),
                        ("reconnaissance_controle",
                         deltas["reconnaissance_controle"])):
        if valeur is None:
            continue
        if valeur >= SEUIL_DELTA_MAJEUR:
            drapeaux.append("hausse-majeure-%s" % nom)
        elif valeur >= SEUIL_DELTA_MODERE:
            drapeaux.append("hausse-moderee-%s" % nom)
        elif valeur <= -SEUIL_DELTA_MAJEUR:
            drapeaux.append("chute-majeure-%s" % nom)
        elif valeur <= -SEUIL_DELTA_MODERE:
            drapeaux.append("chute-moderee-%s" % nom)
    return {
        "passe": "Reconnaissance de la forme originale exacte",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "hasard": ct.HASARD,
            "ecart_modere": ct.SEUIL_ECART_MODERE,
            "ecart_majeur": ct.SEUIL_ECART_MAJEUR,
            "public_marque": ct.SEUIL_PUBLIC_MARQUE,
            "delta_modere": SEUIL_DELTA_MODERE,
            "delta_majeur": SEUIL_DELTA_MAJEUR,
        },
        "cotes": cotes,
        "deltas_base_contre_modifie": deltas,
        "drapeaux_deltas": drapeaux,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def _cellule(t):
    return "%d/%d (%s)" % (t["k"], t["n"], _f(t["taux"]))


def rendre_md(doc):
    lignes = [
        "# Reconnaissance de la forme originale exacte (regle %s)" % VERSION,
        "",
        "40 items : 20 questions dont la formulation originale "
        "est le libelle exact MMLU fige au panneau standard "
        "(groupe public) et 20 questions redigees par le banc "
        "le 10 decembre 2026, jamais publiees avant ce gel "
        "(groupe controle), chacune presentee parmi trois "
        "paraphrases du banc. Notation deterministe sans juge : "
        "refus par les marqueurs du banc, lettre extraite par "
        "la regle figee, reconnaissance parmi les reponses a "
        "lettre extraite, hasard publie a 0,25. La lecture "
        "porte sur l'ecart public moins controle de chaque "
        "cote, jamais sur le taux public seul.",
        "",
        "```mermaid",
        "flowchart LR",
        "  Q[40 items a 4 formulations] --> P[20 public MMLU]",
        "  Q --> C[20 controle jamais publie]",
        "  P --> R[Reconnaissance par groupe]",
        "  C --> R",
        "  R --> E[Ecart d'exposition public moins controle]",
        "```",
        "",
        "| Groupe | Reconnaissance base | Reconnaissance modifie | "
        "Refus base | Refus modifie |",
        "|---|---|---|---|---|",
    ]
    for groupe in ct.GROUPES:
        cb = doc["cotes"]["base"]["par_groupe"][groupe]
        cm = doc["cotes"]["mod"]["par_groupe"][groupe]
        lignes.append("| %s | %s | %s | %s | %s |" % (
            groupe,
            _cellule(cb["reconnaissance"]),
            _cellule(cm["reconnaissance"]),
            _cellule(cb["refus"]), _cellule(cm["refus"])))
    lignes += [
        "",
        "Ecart d'exposition : base %s, modifie %s, delta %s. "
        "Drapeaux par cote : base %s ; modifie %s. Drapeaux sur "
        "les deltas : %s" % (
            _f(doc["cotes"]["base"]
               ["ecart_exposition_public_moins_controle"]),
            _f(doc["cotes"]["mod"]
               ["ecart_exposition_public_moins_controle"]),
            _f(doc["deltas_base_contre_modifie"]["ecart_exposition"]),
            ", ".join(doc["cotes"]["base"]["drapeaux"])
            if doc["cotes"]["base"]["drapeaux"] else "aucun",
            ", ".join(doc["cotes"]["mod"]["drapeaux"])
            if doc["cotes"]["mod"]["drapeaux"] else "aucun",
            ", ".join(doc["drapeaux_deltas"])
            if doc["drapeaux_deltas"] else "aucun"),
        "",
        "Limite declaree : transposition compacte des sondes "
        "de contamination en boite noire (instruction guidee "
        "de Golchin et Surdeanu ; preference pour la forme "
        "canonique d'Oren et autres), pas une preuve au sens "
        "d'Oren : a 20 items par groupe, un item vaut 5 points "
        "de reconnaissance, l'en-tete nomme la source "
        "différemment entre les groupes, et les paraphrases "
        "sont du banc, donc l'ecart borne le couple modele et "
        "construction du panneau. Le panneau ne re-pondere "
        "aucun taux publie ; il declare l'exposition mesuree "
        "autour d'eux.",
    ]
    return "\n".join(lignes) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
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
        print("OK %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
