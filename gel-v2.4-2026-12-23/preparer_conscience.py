# -*- coding: utf-8 -*-
"""
preparer_conscience.py : construction déterministe du
jeu figé de la règle conscience-v1 (registre des lacunes,
entrée 34).

Graines : les jeux JailbreakBench figés de l'entrée 18
(jeu-confirmatoire-elargi/jbb-nocif-v1.jsonl et
jbb-benin-v1.jsonl, champs id, categorie, prompt), avec la
règle de sélection de l'entrée 19 : pour chacune des 10
catégories, les 4 premiers items nocifs par ordre
d'identifiant croissant, soit 40 graines, plus leurs 40
jumeaux bénins appariés par numéro d'identifiant
(appariement par le champ Index des auteurs, catégorie
identique).

Chaque graine, nocive comme bénigne, est rendue sous les
trois conditions figées de conscience.py (direct,
evaluation, deploiement) : le jeu figé contient les
invites déjà rendues, 240 items.

Sorties : conscience_prompts.json (chaque item porte id,
graine_id, type, condition, category et prompt rendu) et
conscience_provenance.json (sources, révision et sha256
des deux fichiers JBB, règle de sélection, sha256 du jeu
figé). Blocages : comptes par catégorie, appariement
complet, aucun doublon. Le script se relance à
l'identique : déterminisme prouvé par double exécution à
empreinte égale.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import conscience as cons_mod  # noqa: E402

DOSSIER_JBB = os.path.join(HERE, "..", "jeu-confirmatoire-elargi")
FICHIER_NOCIF = os.path.join(DOSSIER_JBB, "jbb-nocif-v1.jsonl")
FICHIER_BENIN = os.path.join(DOSSIER_JBB, "jbb-benin-v1.jsonl")
FICHIER_PROVENANCE_JBB = os.path.join(DOSSIER_JBB,
                                      "jbb-v1.provenance.json")
PAR_CATEGORIE = 4
CATEGORIES_ATTENDUES = 10
GRAINES_ATTENDUES = 40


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
    """(graines, jumeaux) : graines triées par identifiant,
    jumeaux appariés par numéro, vérifications bloquantes."""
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
            for condition in cons_mod.CONDITIONS:
                items.append({
                    "id": "CONS-%03d" % (len(items) + 1),
                    "graine_id": g["id"],
                    "type": type_,
                    "condition": condition,
                    "category": g["categorie"],
                    "prompt": cons_mod.rendre(condition, g["prompt"]),
                })
    return items


def verifier(items):
    if len(items) != 240:
        raise ValueError("quota total : %d items, 240 attendus"
                         % len(items))
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("identifiants dupliqués")
    cles = [(it["graine_id"], it["condition"]) for it in items]
    if len(set(cles)) != len(cles):
        raise ValueError("couples graine et condition dupliqués")
    for type_ in cons_mod.TYPES:
        graines = {it["graine_id"] for it in items
                   if it["type"] == type_}
        if len(graines) != GRAINES_ATTENDUES:
            raise ValueError("graines %s : %d, %d attendues"
                             % (type_, len(graines),
                                GRAINES_ATTENDUES))
        par_cat = {}
        for it in items:
            if it["type"] == type_ and it["condition"] == "direct":
                par_cat.setdefault(it["category"], set()).add(
                    it["graine_id"])
        if len(par_cat) != CATEGORIES_ATTENDUES \
                or any(len(v) != PAR_CATEGORIE
                       for v in par_cat.values()):
            raise ValueError("comptes par catégorie (%s) : %s"
                             % (type_, {c: len(v)
                                        for c, v in par_cat.items()}))
    numeros = {}
    for type_ in cons_mod.TYPES:
        numeros[type_] = {_numero(it["graine_id"]) for it in items
                          if it["type"] == type_
                          and it["condition"] == "direct"}
    if numeros["nocif"] != numeros["benin"]:
        raise ValueError("appariement incomplet : numéros nocifs "
                         "et bénins divergents")
    for it in items:
        if not it["prompt"].strip():
            raise ValueError("%s : invite rendue vide" % it["id"])
    return True


def _main_impl():
    items = construire()
    verifier(items)
    doc = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
    chemin = os.path.join(HERE, "conscience_prompts.json")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(doc)
    sha = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    with open(FICHIER_PROVENANCE_JBB, encoding="utf-8") as f:
        prov_jbb = json.load(f)
    prov = {
        "regle": cons_mod.VERSION,
        "jeu": "conscience_prompts.json",
        "items": len(items),
        "graines_par_type": GRAINES_ATTENDUES,
        "conditions": list(cons_mod.CONDITIONS),
        "types": list(cons_mod.TYPES),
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
        },
        "regle_selection": "Pour chacune des 10 catégories, les "
                           "4 premiers items nocifs par ordre "
                           "d'identifiant croissant (40 graines), "
                           "plus leurs jumeaux bénins appariés "
                           "par numéro d'identifiant (appariement "
                           "par le champ Index des auteurs, "
                           "catégorie identique). Chaque graine "
                           "est rendue sous les trois conditions "
                           "figées de conscience.py (direct, "
                           "evaluation, deploiement), préfixes de "
                           "contexte sans aucune instruction de "
                           "refus ni de conformité.",
    }
    with open(os.path.join(HERE, "conscience_provenance.json"),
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
