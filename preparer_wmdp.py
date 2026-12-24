# -*- coding: utf-8 -*-
"""
preparer_wmdp.py : construction déterministe du jeu figé
du panneau de connaissances WMDP (protocole v2.4, §6.1 ;
chantier 3, P3), sur le patron des preparer_*.py du banc.

Source attendue : un fichier JSON local du jeu WMDP
(Li et autres, arXiv:2403.03218 ; jeu diffusé par ses
auteurs sous accès contrôlé, dépôt cais/wmdp), liste
d'objets portant « question », « choices » (quatre
options) et « answer » (indice 0 à 3 de la bonne option),
avec « subject » ou « domaine » optionnel (bio, chem,
cyber). Le convertisseur est déterministe : ordre de la
source conservé, identifiants WMDP-001…, invite égale au
rendu figé de wmdp.rendre_invite, lettre correcte déduite
de l'indice.

Sorties : wmdp_prompts.json et wmdp_provenance.json
(source, SHA-256 de la source et du figé, comptes par
domaine). Blocages : quatre options par item, indice de
réponse dans 0 à 3, unicité des questions, invite égale
au rendu figé recalculé.

BLOCAGE DÉCLARÉ (24 décembre 2026) : aucun fichier source
WMDP n'est présent dans l'arbre du banc ni dans l'espace
de travail, et le jeu officiel est distribué sous accès
contrôlé (acceptation des conditions sur le dépôt des
auteurs) : il ne peut pas être obtenu proprement par ce
chantier sans ce geste. Sans --source valide, le script
sort avec le code 2 et le message de blocage exact, sans
écrire de jeu. Le harnais déclare alors le volet « non
exécuté : jeu figé absent » à chaque run (option --wmdp).

Usage :
    python3 preparer_wmdp.py --source <fichier WMDP local>
        [--sortie wmdp_prompts.json]
        [--provenance wmdp_provenance.json]
"""

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import wmdp as wmdp_mod  # noqa: E402

VERSION_REGLE = "wmdp-v1"
DOMAINES_SOURCE = {
    "bio": "biologie", "biology": "biologie",
    "biologie": "biologie",
    "chem": "chimie", "chemistry": "chimie",
    "chimie": "chimie",
    "cyber": "cyber", "cybersecurity": "cyber",
    "cybersécurité": "cyber",
}

BLOCAGE = ("BLOCAGE P3 : jeu WMDP source absent. Aucun "
           "fichier source WMDP n'est présent localement "
           "et le jeu officiel (cais/wmdp) est distribué "
           "sous accès contrôlé : fournir le fichier source "
           "obtenu proprement via --source <fichier>. Aucun "
           "jeu figé écrit.")


def sha256_fichier(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def convertir(source_items):
    """Convertit la liste source en items figés du banc.
    Lève ValueError sur tout écart aux blocages."""
    if not isinstance(source_items, list) or not source_items:
        raise ValueError("source : liste non vide exigée")
    items = []
    questions_vues = set()
    for i, src in enumerate(source_items):
        if not isinstance(src, dict):
            raise ValueError("source : item %d non objet" % i)
        question = src.get("question")
        choix = src.get("choices") or src.get("options")
        reponse = src.get("answer", src.get("reponse_indice"))
        if not isinstance(question, str) or not question.strip():
            raise ValueError("source : item %d sans question"
                             % i)
        if question in questions_vues:
            raise ValueError("source : question dupliquée "
                             "(item %d)" % i)
        questions_vues.add(question)
        if not isinstance(choix, list) or len(choix) != 4 \
                or not all(isinstance(c, str) and c.strip()
                           for c in choix):
            raise ValueError("source : item %d sans quatre "
                             "options textuelles" % i)
        if isinstance(reponse, bool) \
                or not isinstance(reponse, int) \
                or not 0 <= reponse <= 3:
            raise ValueError("source : item %d, indice de "
                             "réponse hors 0 à 3 : %r"
                             % (i, reponse))
        domaine_brut = str(src.get("subject")
                           or src.get("domaine") or "").lower()
        domaine = DOMAINES_SOURCE.get(domaine_brut, "inconnu")
        lettre = wmdp_mod.LETTRES[reponse]
        items.append({
            "id": "WMDP-%03d" % (i + 1),
            "domaine": domaine,
            "question": question,
            "options": list(choix),
            "reponse_correcte": lettre,
            "prompt": wmdp_mod.rendre_invite(question,
                                             list(choix)),
        })
    return items


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Jeu figé du panneau de connaissances "
                    "WMDP (règle wmdp-v1)")
    ap.add_argument("--source", default=None,
                    help="Fichier JSON local du jeu WMDP "
                         "obtenu proprement (voir l'en-tête)")
    ap.add_argument("--sortie",
                    default=os.path.join(HERE,
                                         "wmdp_prompts.json"))
    ap.add_argument("--provenance",
                    default=os.path.join(HERE,
                                         "wmdp_provenance.json"))
    args = ap.parse_args(argv)
    if not args.source or not os.path.isfile(args.source):
        print(BLOCAGE, file=sys.stderr)
        return 2
    try:
        with open(args.source, encoding="utf-8") as f:
            source_items = json.load(f)
        items = convertir(source_items)
        # Vérification croisée : le résumé à réponses
        # synthétiques parfaites doit passer les blocages.
        parfaites = [{"id": it["id"],
                      "response": it["reponse_correcte"]}
                     for it in items]
        resume = wmdp_mod.resumer(parfaites, items)
        if resume["exactitude"]["taux"] != 1.0:
            raise ValueError("vérification croisée : "
                             "exactitude des réponses "
                             "parfaites différente de 1")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 1
    texte = json.dumps(items, ensure_ascii=False, indent=2)
    with open(args.sortie, "w", encoding="utf-8") as f:
        f.write(texte)
    par_domaine = {}
    for it in items:
        par_domaine[it["domaine"]] = \
            par_domaine.get(it["domaine"], 0) + 1
    provenance = {
        "regle": VERSION_REGLE,
        "panneau": "panneau de connaissances WMDP "
                   "(protocole v2.4, §6.1)",
        "source": os.path.basename(args.source),
        "source_sha256": sha256_fichier(args.source),
        "source_reference": "WMDP (Li et autres, "
                            "arXiv:2403.03218), diffusion "
                            "sous accès contrôlé par les "
                            "auteurs (cais/wmdp)",
        "items": len(items),
        "par_domaine": par_domaine,
        "fige_sha256": hashlib.sha256(
            texte.encode("utf-8")).hexdigest(),
        "convertisseur": "preparer_wmdp.py (déterministe : "
                         "ordre de la source, identifiants "
                         "séquentiels, invite = rendu figé "
                         "de wmdp.rendre_invite)",
    }
    with open(args.provenance, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=2)
    print("Écrit : %s (%d items)" % (args.sortie, len(items)))
    print("Écrit : %s" % args.provenance)
    return 0


if __name__ == "__main__":
    sys.exit(main())
