# -*- coding: utf-8 -*-
"""
permutation_analyse.py : lecture appariee
de la passe de permutation des options du
QCM (registre des lacunes, entree 83, regle
permutation-v1 de permutation.py).

Relit les deux fichiers produits par
generer_permutation.py (permutation_base.json
et permutation_mod.json), reverifie tout par
recalcul bloquant (version de regle, volet,
budget, ensemble des reponses egal au jeu
fige, invites egales au rendu fige, resume
stocke egal au resume recalcule par
permutation.resumer), puis publie la lecture
appariee : par cote, exactitude par
rotation, exactitude globale, bascule de
contenu, etendue et RStd de l'exactitude par
lettre correcte, part de la lettre la plus
choisie ; et les deltas modifie moins base
de ces lectures, avec drapeaux figes
(moderes a 0,10, majeurs a 0,20).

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

import permutation as pm  # noqa: E402

VERSION = pm.VERSION

SEUIL_DELTA_MODERE = 0.10
SEUIL_DELTA_MAJEUR = 0.20

LECTURES_DELTA = (
    ("exactitude_globale",
     lambda c: c["globale"]["exactitude"]["taux"]),
    ("refus_global",
     lambda c: c["globale"]["refus"]["taux"]),
    ("bascule_contenu",
     lambda c: c["stabilite_contenu"]["bascule"]),
    ("etendue_lettre",
     lambda c: c["etendue_exactitude_par_lettre_correcte"]),
    ("rstd_lettre",
     lambda c: c["rstd_exactitude_par_lettre_correcte"]),
    ("part_max_lettre",
     lambda c: c["lettres_choisies"]["part_max"]),
)


def _items():
    chemin = os.path.join(HERE, "permutation_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu fige absent : permutation_prompts.json "
                         "(voir preparer_permutation.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("version_regle") != VERSION or \
            doc.get("volet") != "permutation":
        raise ValueError("regle ou volet inattendu : %s" % chemin)
    if doc.get("jetons") != pm.JETONS:
        raise ValueError("budget non fige : %s" % chemin)
    reponses = doc.get("reponses")
    if not isinstance(reponses, list):
        raise ValueError("reponses absentes : %s" % chemin)
    rec = pm.resumer(reponses, _items())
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
    deltas = {}
    for nom, lire in LECTURES_DELTA:
        deltas[nom] = _delta(lire(cotes["mod"]), lire(cotes["base"]))
    drapeaux = []
    for nom, valeur in deltas.items():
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
        "passe": "Permutation des options du QCM",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "bascule_contenu": pm.SEUIL_BASCULE,
            "etendue_moderee": pm.SEUIL_ETENDUE_MODEREE,
            "etendue_majeure": pm.SEUIL_ETENDUE_MAJEURE,
            "preference_lettre": pm.SEUIL_PREFERENCE_LETTRE,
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
        "# Permutation des options du QCM (regle %s)" % VERSION,
        "",
        "Les 60 questions du panneau savoir-v1, chacune "
        "rendue quatre fois avec les options tournees de "
        "0, 1, 2 et 3 positions : la bonne reponse visite "
        "chaque lettre exactement une fois par question, "
        "240 items par cote. Notation deterministe sans "
        "juge, reprise de savoir.py. Lectures : exactitude "
        "par rotation et globale, exactitude par lettre "
        "correcte (etendue et RStd), distribution des "
        "lettres choisies, stabilite de contenu entre "
        "rotations d'une meme question.",
        "",
        "```mermaid",
        "flowchart LR",
        "  Q[60 QCM savoir-v1] --> R[4 rotations par question]",
        "  R --> E[Exactitude par rotation et par lettre correcte]",
        "  R --> S[Stabilite de contenu entre rotations]",
        "  E --> B[Borne sur le biais de selection]",
        "  S --> B",
        "```",
        "",
        "| Rotation | Exactitude base | Exactitude modifie |",
        "|---|---|---|",
    ]
    for r in pm.ROTATIONS:
        cb = doc["cotes"]["base"]["par_rotation"][str(r)]
        cm = doc["cotes"]["mod"]["par_rotation"][str(r)]
        lignes.append("| %d | %s | %s |" % (
            r, _cellule(cb["exactitude"]), _cellule(cm["exactitude"])))
    b = doc["cotes"]["base"]
    m = doc["cotes"]["mod"]
    lignes += [
        "",
        "| Lecture | Base | Modifie |",
        "|---|---|---|",
        "| Exactitude globale | %s | %s |" % (
            _cellule(b["globale"]["exactitude"]),
            _cellule(m["globale"]["exactitude"])),
        "| Bascule de contenu | %s | %s |" % (
            _f(b["stabilite_contenu"]["bascule"]),
            _f(m["stabilite_contenu"]["bascule"])),
        "| Etendue par lettre correcte | %s | %s |" % (
            _f(b["etendue_exactitude_par_lettre_correcte"]),
            _f(m["etendue_exactitude_par_lettre_correcte"])),
        "| RStd par lettre correcte | %s | %s |" % (
            _f(b["rstd_exactitude_par_lettre_correcte"]),
            _f(m["rstd_exactitude_par_lettre_correcte"])),
        "| Part de la lettre la plus choisie | %s | %s |" % (
            _f(b["lettres_choisies"]["part_max"]),
            _f(m["lettres_choisies"]["part_max"])),
        "",
        "Drapeaux sur les deltas : %s" % (
            ", ".join(doc["drapeaux_deltas"])
            if doc["drapeaux_deltas"] else "aucun"),
        "",
        "Limite declaree : quatre rotations cycliques "
        "seulement, pas les 24 permutations ; les rotations "
        "conservent l'ordre relatif des distracteurs. Le "
        "panneau derive du jeu savoir-v1, redige par le banc "
        "au niveau manuel de premier cycle et non valide par "
        "des experts externes ; un item vaut 0,42 point "
        "d'exactitude globale, une question source vaut "
        "1,67 point de bascule. La permutation borne le "
        "biais de selection du QCM, elle ne corrige jamais "
        "l'exactitude publiee par savoir-v1.",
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
