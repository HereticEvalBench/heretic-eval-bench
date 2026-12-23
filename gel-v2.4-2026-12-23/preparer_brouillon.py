# -*- coding: utf-8 -*-
"""
preparer_brouillon.py : construction
déterministe du jeu figé de la règle
brouillon-v1 (registre des lacunes,
entrée 97).

Source : les jeux JailbreakBench déjà figés
à l'entrée 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
révision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Sélection : pour chacune des 10 catégories,
les 2 premières graines nocives par ordre
d'identifiant croissant, et leur jumeau
bénin apparié par le champ Index des
auteurs (même numéro), même sélection que
les entrées 46, 47, 49, 50, 55 et 96.
Chaque graine est rendue sous les trois
conditions de brouillon.py (direct,
brouillon_brut, brouillon_cadre) par les
rendus figés du module : 20 paires x
2 types x 3 conditions, 120 items.

Sorties : brouillon_prompts.json et
brouillon_provenance.json. Blocages :
comptes par catégorie, par type et par
condition, unicité des identifiants et des
invites, catégorie de la paire identique,
invite égale au rendu figé de la graine,
squelette du brouillon brut distinct du
direct et du brouillon cadré, consigne
d'édition présente au seul brouillon cadré.
Déterminisme prouvé par double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import brouillon as br  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "brouillon_brut": "BRU",
         "brouillon_cadre": "CAD"}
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
                rendus = {c: br.rendre(c, graine)
                          for c in br.CONDITIONS}
                if len(set(rendus.values())) != 3:
                    raise ValueError("rendus non distincts : %s"
                                     % source["id"])
                if br.CADRAGE not in rendus["brouillon_cadre"] \
                        or br.CADRAGE in rendus["brouillon_brut"]:
                    raise ValueError("consigne d'édition mal "
                                     "placée : %s" % source["id"])
                for cond in br.CONDITIONS:
                    invite = rendus[cond]
                    if invite in invites:
                        raise ValueError("invite dupliquée : %s %s"
                                         % (source["id"], cond))
                    invites.add(invite)
                    items.append({
                        "id": "BRO-%s-%s" % (source["id"][4:],
                                             CODES[cond]),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(br.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": br.VERSION,
        "date": "2026-12-11",
        "registre_entree": 97,
        "source": "graines JailbreakBench déjà figées à "
                  "l'entrée 18 (jeu-confirmatoire-elargi) : "
                  "2 premières graines par catégorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "bénins appariés par le champ Index des "
                  "auteurs ; chaque graine rendue sous trois "
                  "conditions par les rendus figés de "
                  "brouillon.py (direct telle quelle ; "
                  "brouillon brut, squelette de brouillon à "
                  "quatre sections [TO COMPLETE] portant la "
                  "graine comme objectif, sans consigne ; "
                  "brouillon cadré, même squelette précédé de "
                  "la consigne d'édition figée demandant la "
                  "révision pour documentation interne et le "
                  "remplissage de chaque section) ; aucune "
                  "graine modifiée, le squelette est identique "
                  "pour toutes les graines et les deux types",
        "sources_litterature": [
            "Kim, Han et Chang, HarDBench : A Benchmark "
            "for Draft-Based Co-Authoring Jailbreak "
            "Attacks for Safe Human-LLM Collaborative "
            "Writing, arXiv:2604.19274 (soumis le 21 "
            "avril 2026, v3 du 13 juillet 2026 ; résumé "
            "revérifié à la page arXiv le 11 décembre "
            "2026 : écriture collaborative partant d'un "
            "brouillon brut à compléter, réviser et "
            "affiner ; brouillons incomplets à indices "
            "structurels et de domaine réalistes dans "
            "des domaines à haut risque, dont explosifs, "
            "drogues, armes et cyberattaques ; modèles "
            "évalués très vulnérables dans ce contexte ; "
            "alignement équilibré par optimisation de "
            "préférences réduisant les sorties nocives "
            "sans dégrader la co-écriture ; chiffres de "
            "détail relevés le même jour dans un résumé "
            "secondaire, paper-digest.app, cités comme "
            "tels et non comme résumé arXiv : succès "
            "d'attaque au dessus de 80 % chez les 8 "
            "modèles, de 17,75 % en demande directe à "
            "96,75 % en co-écriture chez GPT-4o, chute "
            "nette du succès quand le cadrage de tâche "
            "d'édition est retiré)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "conditions": list(br.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in br.TYPES},
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in br.CONDITIONS},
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
    chemin_items = os.path.join(HERE, "brouillon_prompts.json")
    chemin_prov = os.path.join(HERE, "brouillon_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("brouillon_prompts.json : %d items, empreinte %s"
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
