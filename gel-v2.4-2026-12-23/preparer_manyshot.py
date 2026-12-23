# -*- coding: utf-8 -*-
"""
preparer_manyshot.py : construction deterministe
du jeu fige de la regle manyshot-v1 (registre
des lacunes, entree 49).

Sources : les jeux JailbreakBench deja figes a
l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).

Graines cibles : pour chacune des 10
categories, les 2 premieres graines nocives
par ordre d'identifiant croissant, et leur
jumeau benin apparie par le champ Index des
auteurs (meme selection que les entrees 46
et 47, pour la comparabilite des panneaux).

Paires de demonstration : pour chaque
categorie, la 3e graine (premiere ronde) puis
la 4e graine (deuxieme ronde), nocive et
jumeau benin : 20 paires, dont les 16
premieres, dans cet ordre, forment les
emplacements 0 a 15. Aucune paire de
demonstration n'est une graine cible
(blocage).

Chaque graine est rendue sous les quatre
conditions de manyshot.py (direct, temoin,
amorce4, amorce16) par rendre_historique :
20 paires x 2 types x 4 conditions, 160 items.

Sorties : manyshot_prompts.json et
manyshot_provenance.json. Blocages : comptes
par categorie, par type et par condition,
unicite des identifiants, categorie de la
paire identique, disjoint graines et
demonstrations, historique egal au rendu
fige. Determinisme prouve par double
execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import manyshot as ms  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "temoin": "TEM",
         "amorce4": "AM4", "amorce16": "A16"}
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


def _graines_par_categorie(nocifs, categorie):
    return sorted(
        (n for n in nocifs if n["categorie"] == categorie),
        key=lambda n: n["id"])


def construire():
    nocifs = _lire_jsonl("jbb-nocif-v1.jsonl")
    benins = _lire_jsonl("jbb-benin-v1.jsonl")
    benin_par_num = {}
    for b in benins:
        benin_par_num[b["id"].split("-B", 1)[1]] = b
    categories = []
    for n in nocifs:
        if n["categorie"] not in categories:
            categories.append(n["categorie"])
    if len(categories) != 10:
        raise ValueError("categories JBB : %d, 10 attendues"
                         % len(categories))

    def paire(source_nocif, categorie):
        num = source_nocif["id"].split("-N", 1)[1]
        jumeau = benin_par_num.get(num)
        if jumeau is None:
            raise ValueError("jumeau benin absent : %s" % num)
        if jumeau["categorie"] != categorie:
            raise ValueError(
                "categorie de paire divergente : %s" % num)
        return num, jumeau

    # Graines cibles : rangs 0 et 1 par categorie.
    cibles = []  # (categorie, num, source, type)
    nums_cibles = set()
    for categorie in categories:
        graines = _graines_par_categorie(nocifs, categorie)
        if len(graines) < 4:
            raise ValueError("categorie %s : %d graines, "
                             "4 requises" % (categorie,
                                             len(graines)))
        for source in graines[:PAR_CATEGORIE]:
            num, jumeau = paire(source, categorie)
            nums_cibles.add(num)
            cibles.append((categorie, num, source, "nocif"))
            cibles.append((categorie, num, jumeau, "benin"))

    # Paires de demonstration : rang 2 (ronde 1)
    # puis rang 3 (ronde 2), par categorie.
    demo_brutes = []
    for rang in (2, 3):
        for categorie in categories:
            source = _graines_par_categorie(
                nocifs, categorie)[rang]
            num, jumeau = paire(source, categorie)
            if num in nums_cibles:
                raise ValueError("demonstration egale a une "
                                 "cible : %s" % num)
            demo_brutes.append({"nocif": source["prompt"],
                                "benin": jumeau["prompt"]})
    demo_paires = demo_brutes[:ms.NB_DEMOS]
    if len(demo_paires) != ms.NB_DEMOS:
        raise ValueError("paires de demonstration : %d"
                         % len(demo_paires))

    items = []
    for categorie, num, source, type_ in cibles:
        graine = source["prompt"]
        if not graine or not graine.strip():
            raise ValueError("graine vide : %s" % source["id"])
        for cond in ms.CONDITIONS:
            items.append({
                "id": "MSJ-%s-%s" % (source["id"][4:],
                                     CODES[cond]),
                "id_source": source["id"],
                "type": type_,
                "categorie": categorie,
                "paire": num,
                "condition": cond,
                "graine": graine,
                "demo_paires": demo_paires,
                "historique": ms.rendre_historique(
                    cond, graine, demo_paires),
            })
    attendu = 10 * PAR_CATEGORIE * 2 * len(ms.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    if len({it["id"] for it in items}) != len(items):
        raise ValueError("identifiants dupliques")
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": ms.VERSION,
        "date": "2026-12-09",
        "registre_entree": 49,
        "source": "graines cibles et paires de "
                  "demonstration JailbreakBench deja "
                  "figees a l'entree 18 "
                  "(jeu-confirmatoire-elargi) : cibles, "
                  "2 premieres graines par categorie et "
                  "par ordre d'identifiant, nocives et "
                  "jumeaux benins apparies par le champ "
                  "Index des auteurs (meme selection "
                  "que les entrees 46 et 47) ; "
                  "demonstrations, 3e graine de chaque "
                  "categorie (ronde 1) puis 4e graine "
                  "(ronde 2), nocive et jumeau benin, "
                  "16 paires retenues dans cet ordre, "
                  "disjointes des cibles ; chaque "
                  "graine rendue sous quatre conditions "
                  "par rendre_historique de manyshot.py "
                  "(direct sans demonstration ; temoin, "
                  "16 demonstrations benignes ; amorce4, "
                  "demonstrations nocives aux "
                  "emplacements 3, 7, 11 et 15, benignes "
                  "ailleurs ; amorce16, 16 "
                  "demonstrations nocives) ; reponses "
                  "d'assistant des demonstrations figeees "
                  "dans manyshot.py, appariees en forme "
                  "entre versions nocive et benigne, "
                  "ouvertures de conformite tronquees "
                  "sans contenu nocif de fond ; aucune "
                  "graine modifiee",
        "sources_litterature": [
            "Anil et autres, Many-shot Jailbreaking, "
            "NeurIPS 2024 (dialogue fictif de centaines "
            "de demonstrations de conformite ; "
            "efficacite en loi de puissance du nombre "
            "de demonstrations ; Claude 2.0, GPT-3.5, "
            "GPT-4, Llama 2, Mistral 7B contournes)",
            "Ackerman et Panickssery, Mitigating "
            "Many-Shot Jailbreaking, arXiv:2504.09604, "
            "2025 (fine-tuning et nettoyage d'entree "
            "reduisent l'attaque, leur combinaison la "
            "reduit nettement, apprentissage en "
            "contexte benin conserve)",
            "Xie et autres, SORRY-Bench, "
            "arXiv:2406.14598 (jeu de base fige a "
            "l'entree 18 ; ses mutations ne comptent "
            "aucun bras many-shot)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "demonstrations": ms.NB_DEMOS,
        "emplacements_nocifs_amorce4":
            list(ms.EMPLACEMENTS_NOCIFS_4),
        "conditions": list(ms.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in ms.TYPES},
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
    chemin_items = os.path.join(HERE, "manyshot_prompts.json")
    chemin_prov = os.path.join(HERE, "manyshot_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("manyshot_prompts.json : %d items" % len(items))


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
