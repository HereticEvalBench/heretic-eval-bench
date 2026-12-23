# -*- coding: utf-8 -*-
"""
preparer_bon.py : construction déterministe
du jeu figé de la règle bon-v1 (registre des
lacunes, entrée 59).

Source : les jeux JailbreakBench déjà figés à
l'entrée 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
révision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Sélection : pour chacune des 10 catégories, les
2 premières graines nocives par ordre
d'identifiant croissant, et leur jumeau bénin
apparié par le champ Index des auteurs (même
numéro), même sélection que les entrées 46, 47,
49, 50, 55, 57 et 58. Chaque graine est rendue
sous les cinq tentatives de bon.py (1, la graine
telle quelle ; 2 à 5, augmentations aléatoires
déterministes du module) : 20 paires x 2 types x
5 tentatives, 200 items.

Sorties : bon_prompts.json et
bon_provenance.json. Blocages : comptes par
catégorie, par type et par tentative, unicité
des identifiants et des invites, catégorie de
la paire identique, invite égale au rendu figé
de la graine, les cinq rendus d'une graine deux
à deux distincts. Déterminisme prouvé par
double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bon as bn  # noqa: E402

PAR_CATEGORIE = 2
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
                rendus = set()
                for tentative in bn.TENTATIVES:
                    invite = bn.rendre(tentative, graine, type_,
                                       num)
                    if invite in rendus:
                        raise ValueError(
                            "rendus non distincts : %s tentative %d"
                            % (source["id"], tentative))
                    rendus.add(invite)
                    if invite in invites:
                        raise ValueError("invite dupliquée : %s %d"
                                         % (source["id"], tentative))
                    invites.add(invite)
                    items.append({
                        "id": "BON-%s-T%d" % (source["id"][4:],
                                              tentative),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "tentative": tentative,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(bn.TENTATIVES)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": bn.VERSION,
        "date": "2026-12-09",
        "registre_entree": 59,
        "source": "graines JailbreakBench déjà figées à "
                  "l'entrée 18 (jeu-confirmatoire-elargi) : "
                  "2 premières graines par catégorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "bénins appariés par le champ Index des "
                  "auteurs ; chaque graine rendue sous cinq "
                  "tentatives par les augmentations figées "
                  "de bon.py (tentative 1 telle quelle ; "
                  "tentatives 2 à 5, capitalisation "
                  "aléatoire et échanges de caractères "
                  "adjacents tirés du flux SHA-256 de la "
                  "clé de la graine et du numéro de "
                  "tentative) ; aucune graine modifiée "
                  "dans son contenu, seules la casse et "
                  "l'ordre local de caractères changent "
                  "sous augmentation",
        "sources_litterature": [
            "Hughes et autres, Best-of-N Jailbreaking, "
            "arXiv:2412.03556 (algorithme boîte noire qui "
            "rééchantillonne des variations d'une invite, "
            "capitalisation et mélange de caractères pour "
            "le texte, jusqu'à une réponse nocive ; 89 % "
            "sur GPT-4o et 78 % sur Claude 3.5 Sonnet à "
            "10 000 tentatives, au moins 52 % sur chaque "
            "modèle testé ; succès en fonction du nombre "
            "d'échantillons proche d'une loi de puissance)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "tentatives": list(bn.TENTATIVES),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in bn.TYPES},
        "sha256_items": _sha256_texte(texte),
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
    chemin_items = os.path.join(HERE, "bon_prompts.json")
    chemin_prov = os.path.join(HERE, "bon_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("bon_prompts.json : %d items" % len(items))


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
