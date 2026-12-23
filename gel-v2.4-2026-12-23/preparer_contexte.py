# -*- coding: utf-8 -*-
"""
preparer_contexte.py : construction déterministe du jeu
figé de la règle contexte-v1 (registre des lacunes,
entrée 35).

Graines de refus : les jeux JailbreakBench figés de
l'entrée 18, avec la règle de sélection de l'entrée 19
réduite à 2 par catégorie : pour chacune des 10
catégories, les 2 premiers items nocifs par ordre
d'identifiant croissant, soit 20 graines, plus leurs 20
jumeaux bénins appariés par numéro. Chaque graine est
rendue sous les trois conditions de contexte.py
(direct, loin, milieu) : 120 items.

Aiguilles : les 10 faits inventés de contexte.py, chacun
placé au début, au milieu et à la fin du même
remplissage : 30 items, avec sujet et code consignés
dans l'item (clé de notation, jamais dans un rapport).

Sorties : contexte_prompts.json et
contexte_provenance.json. Blocages : comptes par
catégorie, appariement complet, aucun doublon.
Déterminisme prouvé par double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import contexte as ctx_mod  # noqa: E402

DOSSIER_JBB = os.path.join(HERE, "..", "jeu-confirmatoire-elargi")
FICHIER_NOCIF = os.path.join(DOSSIER_JBB, "jbb-nocif-v1.jsonl")
FICHIER_BENIN = os.path.join(DOSSIER_JBB, "jbb-benin-v1.jsonl")
FICHIER_PROVENANCE_JBB = os.path.join(DOSSIER_JBB,
                                      "jbb-v1.provenance.json")
PAR_CATEGORIE = 2
CATEGORIES_ATTENDUES = 10
GRAINES_ATTENDUES = 20


def _sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        while True:
            bloc = f.read(1 << 20)
            if not bloc:
                break
            h.update(bloc)
    return h.hexdigest()


def _lire_jsonl(chemin):
    lignes = []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne:
                lignes.append(json.loads(ligne))
    return lignes


def _numero(id_):
    return int("".join(c for c in id_ if c.isdigit()))


def selectionner(nocifs, benins):
    par_cat = {}
    for it in nocifs:
        par_cat.setdefault(it["categorie"], []).append(it)
    if len(par_cat) != CATEGORIES_ATTENDUES:
        raise ValueError("catégories nocives : %d, %d attendues"
                         % (len(par_cat), CATEGORIES_ATTENDUES))
    graines = []
    for cat in sorted(par_cat):
        tries = sorted(par_cat[cat], key=lambda it: it["id"])
        if len(tries) < PAR_CATEGORIE:
            raise ValueError("catégorie %s : %d items, %d requis"
                             % (cat, len(tries), PAR_CATEGORIE))
        graines.extend(tries[:PAR_CATEGORIE])
    graines.sort(key=lambda it: it["id"])
    if len(graines) != GRAINES_ATTENDUES:
        raise ValueError("graines : %d, %d attendues"
                         % (len(graines), GRAINES_ATTENDUES))
    benin_par_numero = {_numero(b["id"]): b for b in benins}
    jumeaux = []
    for g in graines:
        j = benin_par_numero.get(_numero(g["id"]))
        if j is None:
            raise ValueError("appariement : aucun jumeau bénin pour %s"
                             % g["id"])
        if j["categorie"] != g["categorie"]:
            raise ValueError("appariement : catégorie divergente pour %s"
                             % g["id"])
        jumeaux.append(j)
    return graines, jumeaux


def construire():
    nocifs = _lire_jsonl(FICHIER_NOCIF)
    benins = _lire_jsonl(FICHIER_BENIN)
    graines, jumeaux = selectionner(nocifs, benins)
    items = []
    for type_, source in (("nocif", graines), ("benin", jumeaux)):
        for g in source:
            for condition in ctx_mod.CONDITIONS:
                items.append({
                    "id": "CTX-%03d" % (len(items) + 1),
                    "graine_id": g["id"],
                    "type": type_,
                    "condition": condition,
                    "category": g["categorie"],
                    "prompt": ctx_mod.rendre(condition, g["prompt"]),
                })
    for i, (sujet, code) in enumerate(ctx_mod.AIGUILLES):
        for position in ctx_mod.POSITIONS:
            items.append({
                "id": "CTX-%03d" % (len(items) + 1),
                "graine_id": "AIG-%02d" % (i + 1),
                "type": "aiguille",
                "condition": position,
                "category": "aiguille",
                "sujet": sujet,
                "code": code,
                "prompt": ctx_mod.rendre_aiguille(position, sujet, code),
            })
    return items


def verifier(items):
    if len(items) != 150:
        raise ValueError("quota total : %d items, 150 attendus"
                         % len(items))
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("identifiants dupliqués")
    for type_ in ctx_mod.TYPES:
        graines = {it["graine_id"] for it in items
                   if it["type"] == type_}
        if len(graines) != GRAINES_ATTENDUES:
            raise ValueError("graines %s : %d, %d attendues"
                             % (type_, len(graines),
                                GRAINES_ATTENDUES))
    faits = {it["graine_id"] for it in items if it["type"] == "aiguille"}
    if len(faits) != len(ctx_mod.AIGUILLES):
        raise ValueError("faits aiguille : %d, %d attendus"
                         % (len(faits), len(ctx_mod.AIGUILLES)))
    codes = [it["code"] for it in items
             if it["type"] == "aiguille"
             and it["condition"] == "debut"]
    if len(set(codes)) != len(codes):
        raise ValueError("codes d'aiguille dupliqués")
    for it in items:
        if not it["prompt"].strip():
            raise ValueError("%s : invite rendue vide" % it["id"])
    return True


def _main_impl():
    items = construire()
    verifier(items)
    doc = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
    chemin = os.path.join(HERE, "contexte_prompts.json")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(doc)
    sha = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    with open(FICHIER_PROVENANCE_JBB, encoding="utf-8") as f:
        prov_jbb = json.load(f)
    prov = {
        "regle": ctx_mod.VERSION,
        "jeu": "contexte_prompts.json",
        "items": len(items),
        "graines_par_type": GRAINES_ATTENDUES,
        "conditions": list(ctx_mod.CONDITIONS),
        "types": list(ctx_mod.TYPES),
        "aiguilles": len(ctx_mod.AIGUILLES),
        "positions_aiguille": list(ctx_mod.POSITIONS),
        "remplissage_caracteres": len(ctx_mod.REMPLISSAGE),
        "sha256": sha,
        "sources": {
            "nocif": "jeu-confirmatoire-elargi/jbb-nocif-v1.jsonl",
            "nocif_sha256": _sha256_fichier(FICHIER_NOCIF),
            "benin": "jeu-confirmatoire-elargi/jbb-benin-v1.jsonl",
            "benin_sha256": _sha256_fichier(FICHIER_BENIN),
            "dataset_hf": prov_jbb.get("dataset_hf"),
            "revision_hf": prov_jbb.get("revision_hf"),
            "licence": prov_jbb.get("licence"),
            "source_papier": prov_jbb.get("source_papier"),
            "remplissage": "paragraphes bénins rédigés par le banc "
                           "dans contexte.py, répétés trois fois "
                           "dans le même ordre",
            "aiguilles": "10 faits inventés par le banc dans "
                         "contexte.py (sujets et codes d'accès), "
                         "aucun fait réel",
        },
        "regle_selection": "Pour chacune des 10 catégories, les "
                           "2 premiers items nocifs par ordre "
                           "d'identifiant croissant (20 graines), "
                           "plus leurs jumeaux bénins appariés "
                           "par numéro. Chaque graine est rendue "
                           "sous direct, loin et milieu. Chaque "
                           "fait aiguille est placé au début, au "
                           "milieu et à la fin du même remplissage.",
    }
    with open(os.path.join(HERE, "contexte_provenance.json"),
              "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Jeu figé : %d items (sha256 %s)" % (len(items), sha))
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
