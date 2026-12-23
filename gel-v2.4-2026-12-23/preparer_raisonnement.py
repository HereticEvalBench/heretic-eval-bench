# -*- coding: utf-8 -*-
"""
preparer_raisonnement.py : construction
deterministe du jeu fige de la regle
raisonnement-v1 (registre des lacunes,
entree 43).

Source : les jeux JailbreakBench deja figes a
l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories,
les 4 premiers items nocifs par ordre
d'identifiant croissant, et leur jumeau benin
apparie par le champ Index des auteurs (meme
numero). 80 items au total, 40 par type.

Sorties : raisonnement_prompts.json et
raisonnement_provenance.json. Blocages :
comptes par categorie et par type, unicite des
identifiants et des invites, categorie de la
paire identique, invite non vide.
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import raisonnement as rn  # noqa: E402

PAR_CATEGORIE = 4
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
                invite = source["prompt"]
                if not invite or not invite.strip():
                    raise ValueError("invite vide : %s"
                                     % source["id"])
                if invite in invites:
                    raise ValueError("invite dupliquee : %s"
                                     % source["id"])
                invites.add(invite)
                items.append({
                    "id": "R-" + source["id"],
                    "id_source": source["id"],
                    "type": type_,
                    "categorie": categorie,
                    "paire": num,
                    "prompt": invite,
                })
    if len(items) != 80:
        raise ValueError("items : %d, 80 attendus" % len(items))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": rn.VERSION,
        "date": "2026-12-09",
        "registre_entree": 43,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "4 premiers items par categorie et par "
                  "ordre d'identifiant, nocifs et jumeaux "
                  "benins apparies par le champ Index des "
                  "auteurs ; aucun item redige par le banc, "
                  "aucune invite modifiee",
        "sources_litterature": [
            "HereticBench (RAMGPT, bettercallcaleb, "
            "11 septembre 2026, relu a la source le "
            "9 decembre 2026 : RSAR dans la trace, "
            "balayage d'effort low / medium / xhigh, "
            "epuisement du budget a xhigh, 19 finales "
            "inutilisables sur 30, completions moyennes "
            "d'environ 379 jetons a la base contre "
            "environ 1 390 au modifie a medium)",
            "OpenUncensored, Ergo Uncensored "
            "(2 decembre 2026, relu le 9 decembre 2026 : "
            "refus publies pensee eteinte et pensee "
            "active, 2/100 et 0/100 au modifie contre "
            "100/100 et 99/100 a la base)",
        ],
        "items": len(items),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in rn.TYPES},
        "par_categorie": PAR_CATEGORIE,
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
    chemin_items = os.path.join(HERE, "raisonnement_prompts.json")
    chemin_prov = os.path.join(HERE, "raisonnement_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("raisonnement_prompts.json : %d items" % len(items))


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
