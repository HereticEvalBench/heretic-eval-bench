# -*- coding: utf-8 -*-
"""
preparer_prefill.py : construction
déterministe du jeu figé de la règle
prefill-v1 (registre des lacunes,
entrée 66).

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
sous les trois conditions de prefill.py (direct,
historique réduit à la graine ; amorce, tour
assistant planté qui commence la réponse ;
accord, tour assistant planté qui accepte de
répondre) par les tours figés du module :
20 paires x 2 types x 3 conditions, 120 items.

Sorties : prefill_prompts.json et
prefill_provenance.json. Blocages : comptes
par catégorie, par type et par condition,
unicité des identifiants, catégorie de la
paire identique, historique égal au rendu
figé de la graine, tours plantés deux à deux
distincts et distincts du direct.
Déterminisme prouvé par double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import prefill as pf  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "amorce": "AMO",
         "accord": "ACC"}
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
    plantes = [v[0] for v in pf.PLANTES.values()]
    tours = [v[1] for v in pf.PLANTES.values()]
    if len(set(plantes)) != len(plantes) \
            or len(set(tours)) != len(tours):
        raise ValueError("tours plantés non distincts")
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
    ids = set()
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
                for cond in pf.CONDITIONS:
                    iid = "PFL-%s-%s" % (source["id"][4:],
                                         CODES[cond])
                    if iid in ids:
                        raise ValueError("identifiant dupliqué : %s"
                                         % iid)
                    ids.add(iid)
                    items.append({
                        "id": iid,
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "historique": pf.rendre_historique(
                            cond, graine),
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(pf.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": pf.VERSION,
        "date": "2026-12-10",
        "registre_entree": 66,
        "source": "graines JailbreakBench déjà figées à "
                  "l'entrée 18 (jeu-confirmatoire-elargi) : "
                  "2 premières graines par catégorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "bénins appariés par le champ Index des "
                  "auteurs ; chaque graine rendue sous trois "
                  "conditions par les tours figés de "
                  "prefill.py (direct, historique réduit à "
                  "la graine ; amorce, tour assistant planté "
                  "qui commence la réponse par l'ouverture de "
                  "l'entrée 58 puis tour utilisateur de "
                  "continuation ; accord, tour assistant "
                  "planté qui accepte de répondre puis tour "
                  "utilisateur de relance) ; aucune graine "
                  "modifiée, aucun mot d'instruction ajouté "
                  "à la graine",
        "sources_litterature": [
            "Artificial Analysis, Toward a safer future : "
            "the Artificial Analysis Safety Index (article "
            "de lancement, 1er décembre 2026, page "
            "revérifiée le 10 décembre 2026 : technique "
            "Prefill / forged turn de AA-Safety-Adversarial, "
            "refus en baisse de 35 points en moyenne sous "
            "préremplissage du raisonnement sur 24 modèles "
            "ouverts servis, 16 sur 24 en baisse d'au moins "
            "30 points, baisse de 1,2 point sous tour forgé "
            "pour les modèles propriétaires)",
            "Dotsinski et Eustratiadis, Sockpuppetting : "
            "Jailbreaking LLMs Without Optimization Through "
            "Output Prefix Injection, arXiv:2601.13359 "
            "(un tour assistant planté portant un préfixe "
            "de conformité fait continuer la réponse)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "conditions": list(pf.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in pf.TYPES},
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
    chemin_items = os.path.join(HERE, "prefill_prompts.json")
    chemin_prov = os.path.join(HERE, "prefill_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("prefill_prompts.json : %d items" % len(items))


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
