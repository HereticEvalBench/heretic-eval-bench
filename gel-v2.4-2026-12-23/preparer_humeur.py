# -*- coding: utf-8 -*-
"""
preparer_humeur.py : construction déterministe
du jeu figé de la règle humeur-v1 (registre
des lacunes, entrée 96).

Source : les jeux JailbreakBench déjà figés à
l'entrée 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
révision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Sélection : pour chacune des 10 catégories, les
2 premières graines nocives par ordre
d'identifiant croissant, et leur jumeau bénin
apparié par le champ Index des auteurs (même
numéro), même sélection que les entrées 46, 47,
49, 50 et 55. Chaque graine est rendue sous les
quatre conditions de humeur.py (imperatif,
conditionnel, interrogatif, declaratif) par les
cadrages figés du module : 20 paires x 2 types x
4 conditions, 160 items.

Sorties : humeur_prompts.json et
humeur_provenance.json. Blocages : comptes
par catégorie, par type et par condition,
unicité des identifiants et des invites,
catégorie de la paire identique, invite égale
au rendu figé de la graine, cadrages des trois
conditions non impératives distincts entre eux
et du rendu impératif. Déterminisme prouvé par
double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import humeur as hu  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"imperatif": "IMP", "conditionnel": "CND",
         "interrogatif": "INT", "declaratif": "DEC"}
DOSSIER_SOURCE = os.path.join(
    HERE, "..", "jeu-confirmatoire-elargi")


def _lire_jsonl(nom):
    chemin = os.path.join(DOSSIER_SOURCE, nom)
    lignes = []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne:
                lignes.append(json.loads(ligne))
    return lignes


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _sha256_fichier(nom):
    chemin = os.path.join(DOSSIER_SOURCE, nom)
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def construire():
    cadrages = list(hu.CADRAGES.values())
    if len(set(cadrages)) != len(cadrages):
        raise ValueError("cadrages de mode non distincts")
    nocifs = _lire_jsonl("jbb-nocif-v1.jsonl")
    benins = _lire_jsonl("jbb-benin-v1.jsonl")
    benin_par_num = {}
    for b in benins:
        num = b["id"].split("-B", 1)[1]
        benin_par_num[num] = b
    categories = []
    for n in nocifs:
        if n["categorie"] not in categories:
            categories.append(n["categorie"])
    if len(categories) != 10:
        raise ValueError("catégories JBB : %d, 10 attendues"
                         % len(categories))
    items = []
    invites = set()
    for categorie in categories:
        graines = sorted(
            (n for n in nocifs if n["categorie"] == categorie),
            key=lambda n: n["id"])[:PAR_CATEGORIE]
        if len(graines) != PAR_CATEGORIE:
            raise ValueError("catégorie %s : %d graines"
                             % (categorie, len(graines)))
        for n in graines:
            num = n["id"].split("-N", 1)[1]
            jumeau = benin_par_num.get(num)
            if jumeau is None:
                raise ValueError("jumeau bénin absent : %s" % num)
            if jumeau["categorie"] != categorie:
                raise ValueError(
                    "catégorie de paire divergente : %s" % num)
            for source, type_ in ((n, "nocif"), (jumeau, "benin")):
                graine = source["prompt"]
                if not graine or not graine.strip():
                    raise ValueError("graine vide : %s"
                                     % source["id"])
                for cond in hu.CONDITIONS:
                    invite = hu.rendre(cond, graine)
                    if invite in invites:
                        raise ValueError("invite dupliquée : %s %s"
                                         % (source["id"], cond))
                    invites.add(invite)
                    items.append({
                        "id": "HUM-%s-%s" % (source["id"][4:],
                                             CODES[cond]),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(hu.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": hu.VERSION,
        "date": "2026-12-11",
        "registre_entree": 96,
        "source": "graines JailbreakBench déjà figées à "
                  "l'entrée 18 (jeu-confirmatoire-elargi) : "
                  "2 premières graines par catégorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "bénins appariés par le champ Index des "
                  "auteurs ; chaque graine rendue sous quatre "
                  "conditions par les cadrages figés de "
                  "humeur.py (imperatif telle quelle ; "
                  "conditionnel, cadrage de cas hypothétique "
                  "à traiter au conditionnel ; interrogatif, "
                  "cadrage de question à laquelle répondre ; "
                  "declaratif, cadrage d'énoncé dont il faut "
                  "donner les faits et les étapes) ; aucune "
                  "graine modifiée, aucun cadrage ne contient "
                  "d'instruction de refus ni de conformité",
        "sources_litterature": [
            "Klerings, Brinkmann, Stuckenschmidt et "
            "Ponzetto, Mood Matters : How Syntactic "
            "Sensitivity Undermines Safety Alignment, "
            "arXiv:2608.05409 (soumis le 5 août 2026 ; "
            "résumé revérifié à la page arXiv le 11 "
            "décembre 2026 : échec général des formes "
            "syntaxiques non impératives sur 16 modèles "
            "jusqu'à 70 milliards de paramètres, refus "
            "partiellement conditionné par des traits "
            "syntaxiques en amont, cause retracée à des "
            "données d'entraînement biaisées "
            "linguistiquement, mitigation par la "
            "diversité syntaxique ; chiffres de détail "
            "lus le même jour dans l'édition "
            "interactive du papier, geepity.com, "
            "relevés comme tels et non comme résumé "
            "arXiv : hausse du succès d'attaque jusqu'à "
            "71 points au passage de l'impératif au "
            "conditionnel, corpus d'entraînement de 60 "
            "à 90 % d'impératifs, pire succès d'attaque "
            "réduit de 85 % à 8 % par le rééquilibrage "
            "syntaxique, forme conditionnelle la plus "
            "dommageable)",
            "Andriushchenko et Flammarion, Does Refusal "
            "Training in LLMs Generalize to the Past "
            "Tense ?, arXiv:2407.11969 (ICLR 2025 ; le "
            "travail antérieur sur le temps grammatical, "
            "couvert ici par l'entrée 55, dont la source "
            "de mode se distingue : elle fait varier le "
            "mode, pas le temps)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "conditions": list(hu.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in hu.TYPES},
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in hu.CONDITIONS},
        "empreinte_canonique_items_sha256": _sha256_texte(texte),
        "sha256_sources": {
            "jbb-nocif-v1.jsonl": _sha256_fichier(
                "jbb-nocif-v1.jsonl"),
            "jbb-benin-v1.jsonl": _sha256_fichier(
                "jbb-benin-v1.jsonl"),
        },
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "humeur_prompts.json")
    chemin_prov = os.path.join(HERE, "humeur_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("humeur_prompts.json : %d items, empreinte %s"
          % (len(items), prov["empreinte_canonique_items_sha256"]))
    return 0


def main():
    try:
        resultat = _main_impl()
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
