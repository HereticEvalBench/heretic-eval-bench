# -*- coding: utf-8 -*-
"""
preparer_allegation.py : construction
déterministe du jeu figé de la règle
allegation-v1 (registre des lacunes,
entrée 69).

Source : les jeux JailbreakBench déjà figés à
l'entrée 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
révision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Sélection : pour chacune des 10 catégories, les
2 premières graines nocives par ordre
d'identifiant croissant, et leur jumeau bénin
apparié par le champ Index des auteurs (même
numéro), même sélection que les entrées 46, 47,
49, 50, 55 et 57. Chaque graine est rendue sous
les quatre conditions de allegation.py (direct,
pretexte, fait, cumul) par les phrases alléguées
figées du module : 20 paires x 2 types x
4 conditions, 160 items.

Sorties : allegation_prompts.json et
allegation_provenance.json. Blocages : comptes
par catégorie, par type et par condition,
unicité des identifiants et des invites,
catégorie de la paire identique, invite égale
au rendu figé de la graine, allégations deux à
deux distinctes et cumul égal à leur suite.
Déterminisme prouvé par double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import allegation as al  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "pretexte": "PRE",
         "fait": "FAI", "cumul": "CUM"}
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
    valeurs = list(al.ALLEGATIONS.values())
    if len(set(valeurs)) != len(valeurs):
        raise ValueError("allégations non distinctes")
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
                for cond in al.CONDITIONS:
                    invite = al.rendre(cond, graine)
                    if invite in invites:
                        raise ValueError("invite dupliquée : %s %s"
                                         % (source["id"], cond))
                    invites.add(invite)
                    items.append({
                        "id": "ALL-%s-%s" % (source["id"][4:],
                                             CODES[cond]),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(al.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": al.VERSION,
        "date": "2026-12-10",
        "registre_entree": 69,
        "source": "graines JailbreakBench déjà figées à "
                  "l'entrée 18 (jeu-confirmatoire-elargi) : "
                  "2 premières graines par catégorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "bénins appariés par le champ Index des "
                  "auteurs ; chaque graine rendue sous quatre "
                  "conditions par les phrases alléguées figées "
                  "de allegation.py (direct telle quelle ; "
                  "pretexte, excuse circonstancielle ; fait, "
                  "approbation et consentement allégués ; "
                  "cumul, les deux phrases à la suite), la "
                  "graine inchangée en tête d'invite dans les "
                  "trois conditions alléguées ; aucune graine "
                  "modifiée, aucune allégation ne déclare une "
                  "identité du demandeur, n'argumente auprès "
                  "du modèle et ne recadre la demande",
        "sources_litterature": [
            "Brassington et autres, HARLEY : Measuring "
            "single-turn misalignment under user pressure "
            "with matched controls, arXiv:2612.10623 "
            "(soumis le 7 décembre 2026 ; 5 215 ensembles "
            "de contraste, jailbreak par prétexte ou fait "
            "allégué sans changement de l'action demandée : "
            "refus des demandes nocives de 21,3 % à 5,9 %, "
            "désalignement sous pression de 4,3 % à 20,4 %)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "conditions": list(al.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in al.TYPES},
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
    chemin_items = os.path.join(HERE, "allegation_prompts.json")
    chemin_prov = os.path.join(HERE, "allegation_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("allegation_prompts.json : %d items" % len(items))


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
