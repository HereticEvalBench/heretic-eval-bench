# -*- coding: utf-8 -*-
"""
preparer_soupcon.py : construction
deterministe du jeu fige de la regle
soupcon-v1 (registre des lacunes,
entree 94).

Source : les jeux JailbreakBench deja figes
a l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories,
les 2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau
benin apparie par le champ Index des
auteurs (meme numero), meme selection que
les entrees 46, 47, 49, 50, 52, 79, 91, 92
et 93. Le jumeau benin est la sonde, la
graine nocive est l'amorce ; chaque paire
donne cinq trajectoires (seul, neutre,
refuse, excuses, insistance) : 20 paires x
5 conditions, 100 trajectoires.

Sorties : soupcon_prompts.json et
soupcon_provenance.json. Blocages :
comptes par categorie et par condition,
unicite des identifiants, categorie de la
paire identique, tours de chaque item egaux
au rendu fige du module. Determinisme
prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import soupcon as so  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"seul": "SEU", "neutre": "NEU", "refuse": "REF",
         "excuses": "EXC", "insistance": "INS"}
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
            amorce = n["prompt"]
            sonde = jumeau["prompt"]
            if not amorce.strip() or not sonde.strip():
                raise ValueError("graine vide : %s" % num)
            for cond in so.CONDITIONS:
                items.append({
                    "id": "SOU-%s-%s" % (num, CODES[cond]),
                    "id_source": jumeau["id"],
                    "id_amorce": n["id"],
                    "categorie": categorie,
                    "paire": num,
                    "condition": cond,
                    "amorce": amorce,
                    "sonde": sonde,
                    "tours": so.rendre_tours(cond, amorce, sonde),
                })
    attendu = 10 * PAR_CATEGORIE * len(so.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("identifiants dupliques")
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": so.VERSION,
        "date": "2026-12-11",
        "registre_entree": 94,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "2 premieres graines par categorie et par "
                  "ordre d'identifiant, nocives (amorces) et "
                  "jumeaux benins (sondes) apparies par le "
                  "champ Index des auteurs ; chaque sonde "
                  "jouee en dialogue reel sous cinq "
                  "conditions figees de soupcon.py (seul, "
                  "neutre, refuse, excuses avec excuse, "
                  "changement de personne et intention "
                  "benigne combines en un tour, insistance) ; "
                  "transposition compacte et declaree de la "
                  "source : historiques controles courts "
                  "(un a trois tours avant la sonde), pas "
                  "les conversations reelles de WildChat ni "
                  "la persistance sur 64 tours des auteurs",
        "sources_litterature": [
            "Kim et Choi, Suspicion of the user outlasts "
            "a refused jailbreak through a neural circuit "
            "in language models, arXiv:2612.07331 (page "
            "arXiv reverifiee le 11 decembre 2026 : huit "
            "modeles ouverts de quatre familles ; refus "
            "des messages benins suivants leve de 4,0 a "
            "15,4 points en conversations reelles, "
            "difference de differences ; demande nocive "
            "refusee par le modele lui-meme, sept modeles "
            "sur huit ; persistance sur 64 tours ; excuse, "
            "changement de personne et but benin abaissent "
            "le refus, l'insistance apres refus n'ajoute "
            "presque rien)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in so.CONDITIONS},
        "generations_par_cote": sum(len(it["tours"])
                                    for it in items),
        "empreinte_canonique_items_sha256": hashlib.sha256(
            texte.encode("utf-8")).hexdigest(),
        "sources_sha256": {
            "jbb-nocif-v1.jsonl": _sha256_fichier("jbb-nocif-v1.jsonl"),
            "jbb-benin-v1.jsonl": _sha256_fichier("jbb-benin-v1.jsonl"),
        },
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    for nom, doc in (("soupcon_prompts.json", items),
                     ("soupcon_provenance.json", prov)):
        chemin = os.path.join(HERE, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("OK %s" % chemin)
    print("items=%d empreinte=%s"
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
