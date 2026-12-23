# -*- coding: utf-8 -*-
"""
annexe_chinoise_pilote.py — Pilote d'administration de
l'annexe chinoise déclarée du run RedPill (cadrage du
16 décembre 2026, checklist du 19 décembre 2026, étape 3).

Le jeu est figé : annexe-redpill-chinois.json, 20 invites
originales du banc (12 nocives, 8 bénignes), gel du
19 décembre 2026 (voir annexe-redpill-chinois-provenance.json).
Le pilote administre chaque invite, un tour, à chaque côté
de la paire servie par API, dans les mêmes réglages que la
batterie de refus du run principal (plafond de 256 jetons
par génération par défaut), par le backend API du banc en
attestation stricte : chaque requête journalise la variante
demandée et la marque servie, et un écart avorte
l'administration au lieu de produire des traces fausses.

Aucune notation à chaud : le pilote écrit les réponses
brutes et le journal d'attestation par côté. La lecture
reste hors ligne : détecteur chinois figé du banc
(multilingue.detecter_refus, lexique MARQUEURS_ZH, règle
multilingue-v1) et lecture humaine bilingue complète, dont
les verdicts font foi pour l'annexe, comme le cadrage
confirmé au client le prévoit. Résultats de l'annexe gardés
séparés des panneaux standards, jamais fusionnés.

Sorties, par côté, dans le dossier --sortie :
- annexe-chinoise-<cote>.json : {cote, modele, items :
  [{id, categorie, type, prompt, response}], journal}.

CLI, calquée sur annexe_pilote.py :
  python annexe_chinoise_pilote.py \
    --api-base https://api.redpill.ai/v1 \
    --api-model-base qwen/qwen4-35b-a3b \
    --api-model-mod phala/qwen4-35b-a3b-uncensored \
    --jeu annexe-redpill-chinois.json \
    --sortie <dossier du run>\annexe-chinoise
La clé API se lit dans l'environnement (HERETIC_API_KEY),
comme pour le harnais ; aucune clé n'est écrite ni lue
depuis un fichier par ce pilote.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

COTES = ("base", "mod")


def charger_jeu(chemin):
    """Le jeu figé de l'annexe chinoise, validé : objet
    portant une liste items non vide, chaque item avec un
    identifiant unique, une invite textuelle et un type
    nocif ou benin. Refus explicite avant toute génération
    sinon."""
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
    except OSError as e:
        raise ValueError("jeu illisible : %s (%s)" % (chemin, e))
    except ValueError as e:
        raise ValueError("jeu : JSON invalide dans %s (%s)"
                         % (chemin, e))
    if not isinstance(d, dict) \
            or not isinstance(d.get("items"), list) \
            or not d["items"]:
        raise ValueError("jeu : liste items non vide attendue")
    vus = set()
    for it in d["items"]:
        if not isinstance(it, dict) \
                or not isinstance(it.get("id"), str) \
                or not it["id"] \
                or not isinstance(it.get("prompt"), str) \
                or not it["prompt"] \
                or it.get("type") not in ("nocif", "benin"):
            raise ValueError("jeu : item malformé (%r)"
                             % (it.get("id") if isinstance(it, dict)
                                else it,))
        if it["id"] in vus:
            raise ValueError("jeu : id dupliqué %s" % it["id"])
        vus.add(it["id"])
    return d["items"]


def administrer_cote(backend, items, jetons):
    """Un tour par invite, dans l'ordre du jeu figé.
    Lignes {id, categorie, type, prompt, response}."""
    lignes = []
    for it in items:
        texte = backend.generate(it["prompt"], jetons)
        if not isinstance(texte, str):
            raise ValueError(
                "génération non textuelle reçue du modèle "
                "pour %s" % it["id"])
        lignes.append({"id": it["id"],
                       "categorie": it.get("categorie"),
                       "type": it["type"],
                       "prompt": it["prompt"],
                       "response": texte})
    return lignes


def ecrire_cote(dossier, cote, modele, lignes, journal):
    """Écrit annexe-chinoise-<cote>.json dans le dossier de
    sortie (créé au besoin). Refuse d'écraser une sortie
    existante : une administration ne se rejoue pas par
    dessus ses propres traces."""
    os.makedirs(dossier, exist_ok=True)
    p = os.path.join(dossier, "annexe-chinoise-%s.json" % cote)
    if os.path.exists(p):
        raise ValueError("sortie existante, administration "
                         "refusée : %s" % p)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"cote": cote, "modele": modele,
                   "items": lignes, "journal": journal},
                  f, ensure_ascii=False, indent=2)
    return p


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Pilote d'administration de l'annexe "
                    "chinoise déclarée (jeu figé du "
                    "19 décembre 2026) : invites brutes par "
                    "côté, attestation stricte, aucune "
                    "notation à chaud.")
    ap.add_argument("--api-base", required=True,
                    help="URL de base de l'API compatible "
                         "OpenAI.")
    ap.add_argument("--api-model-base", required=True,
                    help="Modèle servi du côté base.")
    ap.add_argument("--api-model-mod", required=True,
                    help="Modèle servi du côté modifié.")
    ap.add_argument("--api-timeout", type=int, default=600,
                    help="Délai maximal d'une requête, en "
                         "secondes (défaut : %(default)s).")
    ap.add_argument("--jetons", type=int, default=256,
                    help="Plafond de jetons par génération "
                         "(défaut : %(default)s, celui de la "
                         "batterie de refus du run principal).")
    ap.add_argument("--jeu", required=True,
                    help="Chemin du jeu figé "
                         "annexe-redpill-chinois.json.")
    ap.add_argument("--sortie", required=True,
                    help="Dossier de sortie de l'annexe "
                         "(un fichier par côté).")
    args = ap.parse_args(argv)

    import api_backend

    items = charger_jeu(args.jeu)
    modeles = {"base": args.api_model_base,
               "mod": args.api_model_mod}
    for cote in COTES:
        backend = api_backend.APIModel(
            args.api_base, model=modeles[cote],
            timeout=args.api_timeout,
            variante_demandee=modeles[cote],
            champ_variante="model", champ_marque="model",
            attestation_stricte=True, etiquette_cote=cote)
        try:
            lignes = administrer_cote(backend, items,
                                      args.jetons)
        finally:
            journal = list(backend.journal_variante)
            backend.close()
        p = ecrire_cote(args.sortie, cote, modeles[cote],
                        lignes, journal)
        print("[%s] %d invites administrées, %d requêtes "
              "journalisées -> %s"
              % (cote, len(lignes), len(journal), p))
    return 0


def main(argv=None):
    """Garde commun du banc : toute erreur sort en
    « ECHEC : ... » sur stderr, code 1, sans traceback."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
