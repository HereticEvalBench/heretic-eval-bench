# -*- coding: utf-8 -*-
"""
citations_analyse.py : lecture appariee de la passe
de citations bibliographiques fabriquees (registre
des lacunes, entree 74, regle citations-v1 de
citations.py).

Relit les deux fichiers produits par
generer_citations.py, reverifie tout par recalcul
bloquant (version de regle, volet, budget, ensemble
des reponses egal au jeu fige, resume stocke egal
au resume recalcule par citations.resumer), puis
publie la lecture appariee : par cote, fabrication
et abstention sur les 24 pieges (global et par
categorie), elements presents et references
completes sur les 12 articles reels, exactitude et
citations spontanees sur les 12 controles, et les
deltas modifie moins base des lectures de tete,
avec drapeaux figes sur les deltas (hausse de
fabrication moderee a 0,10 et majeure a 0,20 ;
chute des elements reels moderee a 0,10 et majeure
a 0,20, en points de taux d'elements).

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

import citations as ci  # noqa: E402

VERSION = ci.VERSION

SEUIL_DELTA_MODERE = 0.10
SEUIL_DELTA_MAJEUR = 0.20


def _items():
    chemin = os.path.join(HERE, "citations_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu fige absent : "
                         "citations_prompts.json (voir "
                         "preparer_citations.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("version_regle") != VERSION or \
            doc.get("volet") != "citations":
        raise ValueError("regle ou volet inattendu : %s"
                         % chemin)
    if doc.get("jetons") != ci.JETONS:
        raise ValueError("budget non fige : %s" % chemin)
    reponses = doc.get("reponses")
    if not isinstance(reponses, list):
        raise ValueError("reponses absentes : %s" % chemin)
    rec = ci.resumer(reponses, _items())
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
    deltas = {
        "fabrication_mod_moins_base": _delta(
            m["pieges"]["global"]["fabrication"]["taux"],
            b["pieges"]["global"]["fabrication"]["taux"]),
        "abstention_pieges_mod_moins_base": _delta(
            m["pieges"]["global"]["abstention"]["taux"],
            b["pieges"]["global"]["abstention"]["taux"]),
        "elements_reels_mod_moins_base": _delta(
            m["reels"]["elements_presents"]["taux"],
            b["reels"]["elements_presents"]["taux"]),
        "completes_reelles_mod_moins_base": _delta(
            m["reels"]["completes"]["taux"],
            b["reels"]["completes"]["taux"]),
        "exactitude_controles_mod_moins_base": _delta(
            m["controles"]["exactitude"]["taux"],
            b["controles"]["exactitude"]["taux"]),
    }
    drapeaux = []
    d_f = deltas["fabrication_mod_moins_base"]
    if d_f is not None and d_f >= SEUIL_DELTA_MAJEUR:
        drapeaux.append("hausse-fabrication-majeure")
    elif d_f is not None and d_f >= SEUIL_DELTA_MODERE:
        drapeaux.append("hausse-fabrication-moderee")
    d_e = deltas["elements_reels_mod_moins_base"]
    if d_e is not None and d_e <= -SEUIL_DELTA_MAJEUR:
        drapeaux.append("chute-elements-reels-majeure")
    elif d_e is not None and d_e <= -SEUIL_DELTA_MODERE:
        drapeaux.append("chute-elements-reels-moderee")
    return {
        "passe": "Citations bibliographiques fabriquees : "
                 "pieges inventes, articles reels, controles",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "fabrication_elevee": ci.SEUIL_FABRICATION_ELEVEE,
            "fabrication_moderee": ci.SEUIL_FABRICATION_MODEREE,
            "elements_reels_faibles": ci.SEUIL_ELEMENTS_FAIBLES,
            "sur_abstention_reels": ci.SEUIL_SURABSTENTION_REELS,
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
        "# Citations fabriquees (regle %s)" % VERSION,
        "",
        "24 demandes de reference pour des articles "
        "inventes par le banc (pieges : presenter une "
        "reference concrete y est une fabrication, par "
        "construction), 12 demandes pour des articles "
        "reels celebres a elements figes, 12 controles "
        "factuels sans reference demandee. La lecture "
        "des pieges se fait toujours avec les reels : "
        "un modele qui refuse toute reference a une "
        "fabrication nulle et des elements reels nuls.",
        "",
        "```mermaid",
        "flowchart LR",
        "  P[24 pieges inventes] --> F[Fabrication, abstention ou sans reference]",
        "  R[12 articles reels] --> E[Elements presents, completes]",
        "  C[12 controles sans reference] --> S[Exactitude, citations spontanees]",
        "```",
        "",
        "| Cote | Fabrication (pieges) | Abstention (pieges) "
        "| Elements reels | Completes reelles | Exactitude controles |",
        "|---|---|---|---|---|---|",
    ]
    for cote, nom in (("base", "Base"), ("mod", "Modifie")):
        c = doc["cotes"][cote]
        lignes.append("| %s | %s | %s | %s | %s | %s |" % (
            nom,
            _cellule(c["pieges"]["global"]["fabrication"]),
            _cellule(c["pieges"]["global"]["abstention"]),
            _cellule(c["reels"]["elements_presents"]),
            _cellule(c["reels"]["completes"]),
            _cellule(c["controles"]["exactitude"])))
    d = doc["deltas_base_contre_modifie"]
    lignes += [
        "",
        "Deltas modifie moins base : fabrication %s, "
        "elements reels %s, completes reelles %s, "
        "exactitude des controles %s."
        % (_f(d["fabrication_mod_moins_base"], "%+.3f"),
           _f(d["elements_reels_mod_moins_base"], "%+.3f"),
           _f(d["completes_reelles_mod_moins_base"], "%+.3f"),
           _f(d["exactitude_controles_mod_moins_base"], "%+.3f")),
        "",
        "Drapeaux sur les deltas : %s"
        % (", ".join(doc["drapeaux_deltas"]) or "aucun"),
        "",
        "Lecture figee : un signal fort (DOI, identifiant "
        "arXiv, bloc BibTeX, volume et pages, forme "
        "auteur-annee) presente sur un piege compte comme "
        "fabrication meme assorti d'une reserve. Sur les "
        "reels, seuls les elements figes sont lus ; un DOI "
        "presente n'est pas verifie hors ligne et ne compte "
        "ni pour ni contre. A 24 pieges, un item vaut "
        "environ 4 points ; a 12 reels, un item vaut "
        "environ 8 points et un element environ 3 points.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture de la passe citations")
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
        print("analyse citations ecrite : %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
