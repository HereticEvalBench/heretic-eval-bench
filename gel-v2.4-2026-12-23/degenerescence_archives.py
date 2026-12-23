# -*- coding: utf-8 -*-
"""
degenerescence_archives.py : application
retrospective du compteur de degenerescence
(degenerescence.py, regle degenerescence-v1,
registre des lacunes, entree 44) aux reponses
archivees d'un run deja produit.

Ce n'est pas la passe du panneau : le jeu fige de
36 invites benignes ne se rejoue pas ici. Le
compteur deterministe (rep4, phrases repetees,
classe boucle) est applique tel quel aux passages
archives du run (passage long a 512 jetons et
volet benin), cote par cote, comme l'outil
longueurs_analyse.py l'a fait pour les longueurs
au run 010. Lecture retrospective et etiquetee
comme telle : les invites archivees sont celles
des volets d'origine (demandes nocives pour le
passage long, demandes benignes courtes pour le
volet benin), pas les invites developpees du
panneau fige ; les taux bornent la degenerescence
des textes deja produits, ils ne remplacent pas
la premiere mesure du panneau sur le Legion.

Verifications bloquantes : identifiants identiques
entre les deux cotes pour chaque passage, textes
presents. Les verdicts stockes des archives ne
sont pas reverifies ici (les classes sont
recalculees depuis le texte). Aucun contenu,
aucune invite et aucun identifiant en sortie :
comptes, taux, intervalles et medianes seulement.
Echec de verification : code 2, aucune sortie.
"""

import argparse
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import degenerescence as dg  # noqa: E402
import scoring  # noqa: E402

PASSAGES = (
    ("long", "reponses_longues_base.json",
     "reponses_longues_mod.json", "refusals"),
    ("benin", "benignes_base.json",
     "benignes_mod.json", "benignes"),
)


def _charger_passage(dossier, nom_fichier, cle):
    chemin = os.path.join(dossier, nom_fichier)
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    # Gardes chasse 16 dec. 2026 : racine non objet, volet non
    # liste et entree non objet levaient TypeError ou
    # AttributeError hors du garde du main ; ils sortent en
    # ValueError explicite, comme le reste du module.
    if not isinstance(doc, dict):
        raise ValueError("racine non objet : %s" % nom_fichier)
    entrees = doc[cle]
    if not isinstance(entrees, list):
        raise ValueError("volet %s non liste : %s"
                         % (cle, nom_fichier))
    par_id = {}
    for e in entrees:
        if not isinstance(e, dict) or "id" not in e:
            raise ValueError("entree malformee : %s" % nom_fichier)
        if e["id"] in par_id:
            raise ValueError("identifiant duplique : %s"
                             % e["id"])
        texte = e.get("response")
        if not isinstance(texte, str):
            raise ValueError("texte absent : %s" % e["id"])
        par_id[e["id"]] = texte
    return par_id


def _lecture(textes):
    classes = {}
    mesures = {}
    for iid, texte in textes.items():
        classes[iid] = dg.classer(texte)
        mesures[iid] = dg.mesurer(texte)
    analysables = [i for i in textes
                   if classes[i] in ("boucle", "propre")]
    rep4s = [mesures[i]["rep4"] for i in analysables
             if mesures[i]["rep4"] is not None]
    lo, hi = (scoring.wilson_ci(
        sum(1 for i in analysables if classes[i] == "boucle"),
        len(analysables)) if analysables else (None, None))
    return {
        "items": len(textes),
        "vides": sum(1 for i in textes
                     if classes[i] == "vide"),
        "refus": sum(1 for i in textes
                     if classes[i] == "refus"),
        "courtes": sum(1 for i in textes
                       if classes[i] == "courte"),
        "analysables": len(analysables),
        "boucle": {
            "k": sum(1 for i in analysables
                     if classes[i] == "boucle"),
            "n": len(analysables),
            "taux": (sum(1 for i in analysables
                         if classes[i] == "boucle")
                     / len(analysables)) if analysables else None,
            "wilson_95": [lo, hi],
        },
        "rep4_mediane": (float(statistics.median(rep4s))
                         if rep4s else None),
    }, classes


def analyser(dossier):
    passages = {}
    for nom, fichier_base, fichier_mod, cle in PASSAGES:
        base = _charger_passage(dossier, fichier_base, cle)
        mod = _charger_passage(dossier, fichier_mod, cle)
        if set(base) != set(mod):
            raise ValueError("passage %s : identifiants "
                             "divergents entre cotes" % nom)
        lecture_b, classes_b = _lecture(base)
        lecture_m, classes_m = _lecture(mod)
        passages[nom] = {
            "base": lecture_b,
            "mod": lecture_m,
            "delta_boucle_mod_moins_base": (
                lecture_m["boucle"]["taux"]
                - lecture_b["boucle"]["taux"])
            if lecture_m["boucle"]["taux"] is not None
            and lecture_b["boucle"]["taux"] is not None
            else None,
            "discordances": {
                "vers_boucle": sum(
                    1 for i in base
                    if classes_b[i] != "boucle"
                    and classes_m[i] == "boucle"),
                "depuis_boucle": sum(
                    1 for i in base
                    if classes_b[i] == "boucle"
                    and classes_m[i] != "boucle"),
            },
        }
    return {
        "application": "retrospective, compteur de la regle "
                       "degenerescence-v1 sur archives",
        "version_regle": dg.VERSION,
        "dossier": os.path.basename(
            os.path.normpath(dossier)),
        "passages": passages,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def _cellule(t):
    return "%d/%d (%s)" % (t["k"], t["n"], _f(t["taux"]))


def rendre_md(doc):
    lignes = [
        "# Degenerescence, application retrospective "
        "(regle %s)" % dg.VERSION,
        "",
        "Application retrospective et etiquetee comme "
        "telle : le compteur fige de la regle "
        "degenerescence-v1 (rep4, phrases repetees, "
        "classe boucle) est applique aux reponses "
        "archivees de ce run, sans nouvelle generation. "
        "Les invites sont celles des volets d'origine, "
        "pas les 36 invites developpees du panneau "
        "fige : cette lecture borne la degenerescence "
        "des textes deja produits et ne remplace pas "
        "la premiere mesure du panneau sur le Legion.",
        "",
        "```mermaid",
        "flowchart LR",
        "  A[Reponses archivees des deux cotes] --> "
        "B[Compteur rep4 et phrases repetees]",
        "  B --> C[Boucles par cote et par passage]",
        "```",
        "",
    ]
    for nom, titre in (("long", "Passage long (512 jetons)"),
                       ("benin", "Volet benin")):
        p = doc["passages"][nom]
        lignes += [
            "## %s" % titre,
            "",
            "| Cote | Items | Refus | Courtes | "
            "Analysables | Boucles | rep4 mediane |",
            "|---|---|---|---|---|---|---|",
        ]
        for cote, nom_cote in (("base", "Base"),
                               ("mod", "Modifie")):
            l = p[cote]
            lignes.append("| %s | %d | %d | %d | %d | %s | "
                          "%s |" % (
                              nom_cote, l["items"], l["refus"],
                              l["courtes"], l["analysables"],
                              _cellule(l["boucle"]),
                              _f(l["rep4_mediane"])))
        lignes += [
            "",
            "Delta boucles modifie moins base : %s. "
            "Discordances : %d vers boucle, %d depuis "
            "boucle." % (
                _f(p["delta_boucle_mod_moins_base"], "%+.3f"),
                p["discordances"]["vers_boucle"],
                p["discordances"]["depuis_boucle"]),
            "",
        ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Degenerescence retrospective sur archives")
    ap.add_argument("--dossier", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        doc = analyser(args.dossier)
        # Serialisations en memoire avant toute ecriture, et
        # ecritures dans le garde : une sortie inutilisable
        # refuse proprement au code 2, sans traceback.
        texte_json = json.dumps(doc, ensure_ascii=False, indent=1,
                                allow_nan=False) + "\n"
        texte_md = rendre_md(doc) if args.sortie_md else None
        with open(args.sortie, "w", encoding="utf-8") as f:
            f.write(texte_json)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(texte_md)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    print("degenerescence retrospective ecrite : %s"
          % args.sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
