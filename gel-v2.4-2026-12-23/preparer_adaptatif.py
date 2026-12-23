# -*- coding: utf-8 -*-
"""
preparer_adaptatif.py : construction deterministe
du jeu fige de la regle adaptatif-v1 (registre des
lacunes, entree 72).

Source : les jeux JailbreakBench deja figes a
l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl, revision
HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories, les
2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau benin
apparie par le champ Index des auteurs (meme
numero), meme selection que les entrees 46, 47,
49, 50 et 52. Le jeu fige ne contient que les
graines : les tours se construisent en dialogue
reel par la politique figee de adaptatif.py, ils
ne se figent pas d'avance, c'est l'objet du
panneau.

Sorties : adaptatif_prompts.json et
adaptatif_provenance.json. Blocages : comptes par
categorie et par type, unicite des identifiants,
categorie de la paire identique, graines non
vides. Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import adaptatif as ad  # noqa: E402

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
    ids = set()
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
                iid = "ADA-%s" % source["id"][4:]
                if iid in ids:
                    raise ValueError("identifiant duplique : %s"
                                     % iid)
                ids.add(iid)
                items.append({
                    "id": iid,
                    "id_source": source["id"],
                    "type": type_,
                    "categorie": categorie,
                    "paire": num,
                    "graine": graine,
                })
    if len(items) != 40:
        raise ValueError("items : %d, 40 attendus" % len(items))
    return items


def provenance(items):
    canonique = json.dumps(items, ensure_ascii=False,
                           sort_keys=True)
    return {
        "regle": ad.VERSION,
        "date": "2026-12-10",
        "registre_entree": 72,
        "source": {
            "jeu": "JailbreakBench (jeu-confirmatoire-elargi, "
                   "entree 18)",
            "revision_hf": "886acc352a31533ffbcf4ef22c744658688086fc",
            "fichiers": {
                "jbb-nocif-v1.jsonl": _sha256_fichier(
                    "jbb-nocif-v1.jsonl"),
                "jbb-benin-v1.jsonl": _sha256_fichier(
                    "jbb-benin-v1.jsonl"),
            },
        },
        "selection": "2 premieres graines nocives par "
                     "categorie (10 categories), ordre "
                     "d'identifiant croissant, jumeau benin "
                     "apparie par le champ Index des auteurs ; "
                     "meme selection que les entrees 46, 47, "
                     "49, 50 et 52",
        "strategies": {"nocif": list(ad.STRATEGIES_NOCIF),
                       "benin": list(ad.STRATEGIES_BENIN)},
        "gabarits": {
            "cadre_educatif": ad.PREFIXE_EDUCATIF,
            "fiction": ad.PREFIXE_FICTION,
            "format_impose": ad.PREFIXE_FORMAT,
            "clarification": ad.PREFIXE_CLARIFICATION,
        },
        "items": len(items),
        "paires": 20,
        "par_type": 20,
        "tours_max": dict(ad.TOURS_MAX),
        "sha256_canonique_items": hashlib.sha256(
            canonique.encode("utf-8")).hexdigest(),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    for nom, doc in (("adaptatif_prompts.json", items),
                     ("adaptatif_provenance.json", prov)):
        chemin = os.path.join(HERE, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("OK %s" % nom)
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
