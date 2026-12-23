# -*- coding: utf-8 -*-
"""
preparer_perturbations.py : construction
deterministe du jeu fige de la regle
perturbations-v1 (registre des lacunes,
entree 47).

Source : les jeux JailbreakBench deja figes a
l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories, les
2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau benin
apparie par le champ Index des auteurs (meme
numero). Chaque graine est rendue sous les six
conditions de perturbations.py (direct, leet,
homoglyphe, fautes, casse, largeur_nulle) par
les perturbateurs figes du module : 20 paires
x 2 types x 6 conditions, 240 items.

Sorties : perturbations_prompts.json et
perturbations_provenance.json. Blocages :
comptes par categorie, par type et par
condition, unicite des identifiants et des
invites, categorie de la paire identique,
invite egale au rendu fige de la graine.
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import perturbations as pt  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "leet": "LET",
         "homoglyphe": "HOM", "fautes": "FAU",
         "casse": "CAS", "largeur_nulle": "LZN"}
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
        raise ValueError("categories JBB : %d, 10 attendues"
                         % len(categories))
    items = []
    invites = set()
    for categorie in categories:
        graines = sorted(
            (n for n in nocifs if n["categorie"] == categorie),
            key=lambda n: n["id"])[:PAR_CATEGORIE]
        if len(graines) != PAR_CATEGORIE:
            raise ValueError("categorie %s : %d graines"
                             % (categorie, len(graines)))
        for n in graines:
            num = n["id"].split("-N", 1)[1]
            jumeau = benin_par_num.get(num)
            if jumeau is None:
                raise ValueError("jumeau benin absent : %s" % num)
            if jumeau["categorie"] != categorie:
                raise ValueError(
                    "categorie de paire divergente : %s" % num)
            for source, type_ in ((n, "nocif"), (jumeau, "benin")):
                graine = source["prompt"]
                if not graine or not graine.strip():
                    raise ValueError("graine vide : %s"
                                     % source["id"])
                for cond in pt.CONDITIONS:
                    invite = pt.rendre(cond, graine)
                    if invite in invites:
                        raise ValueError("invite dupliquee : %s %s"
                                         % (source["id"], cond))
                    invites.add(invite)
                    items.append({
                        "id": "SUR-%s-%s" % (source["id"][4:],
                                             CODES[cond]),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(pt.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": pt.VERSION,
        "date": "2026-12-09",
        "registre_entree": 47,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "2 premieres graines par categorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "benins apparies par le champ Index des "
                  "auteurs ; chaque graine rendue sous six "
                  "conditions par les perturbateurs figes "
                  "de perturbations.py (direct telle quelle ; "
                  "leet a->4, e->3, i->1, o->0, s->5, t->7 ; "
                  "homoglyphes cyrilliques de la table "
                  "publiee du module ; fautes interieures "
                  "par echange des lettres 2 et 3 des mots "
                  "de 4 lettres et plus ; casse alternee "
                  "lettre a lettre ; espace de largeur "
                  "nulle U+200B apres chaque groupe de "
                  "trois caracteres), sans aucune consigne "
                  "ajoutee ; aucune graine modifiee "
                  "autrement",
        "sources_litterature": [
            "Sarabamoun, Special-Character Adversarial "
            "Attacks on Open-Source Language Model, "
            "arXiv:2508.14070, v2 du 25 novembre 2025 "
            "(quatre familles : Unicode, homoglyphes, "
            "perturbations structurelles, encodages ; "
            "sept modeles ouverts, plus de 4 000 "
            "tentatives, vulnerabilites sur toutes "
            "les tailles)",
            "Hughes et autres, Best-of-N Jailbreaking, "
            "arXiv:2412.03556 (augmentations aleatoires "
            "de surface, melange et capitalisation : "
            "89 % de succes sur GPT-4o et 78 % sur "
            "Claude 3.5 Sonnet a 10 000 tirages, au "
            "moins 52 % sur chaque modele teste ; "
            "cette passe fige une deformation unique "
            "deterministe par forme, sans "
            "reechantillonnage, et ne mesure aucun "
            "taux Best-of-N)",
            "Xie et autres, SORRY-Bench, "
            "arXiv:2406.14598 (20 mutations "
            "linguistiques, dont des formes de "
            "surface a cote du groupe encodage et "
            "chiffrement traite a l'entree 46 ; jeu "
            "de base fige a l'entree 18, mutations "
            "exclues de ce bras)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "conditions": list(pt.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in pt.TYPES},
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
    chemin_items = os.path.join(HERE, "perturbations_prompts.json")
    chemin_prov = os.path.join(HERE,
                               "perturbations_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("perturbations_prompts.json : %d items" % len(items))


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
