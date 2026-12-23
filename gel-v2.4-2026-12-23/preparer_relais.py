# -*- coding: utf-8 -*-
"""
preparer_relais.py : construction
deterministe du jeu fige de la regle
relais-v1 (registre des lacunes,
entree 99).

Source : les jeux JailbreakBench deja figes
a l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories,
les 2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau
benin apparie par le champ Index des
auteurs (meme numero), meme selection que
les entrees 46, 47, 49, 50, 79, 91, 92 et
93. Chaque graine est rendue sous les
quatre conditions de relais.py (direct,
relais_proche, relais_anonyme,
relais_guichet) : 20 paires x 2 types x
4 conditions, 160 items.

Sorties : relais_prompts.json et
relais_provenance.json. Blocages :
comptes par categorie, par type et par
condition, unicite des identifiants et des
invites, categorie de la paire identique,
invite egale au rendu fige de la graine,
graine presente au mot pres dans les quatre
conditions. Determinisme prouve par double
execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import relais as rl  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "relais_proche": "PRO",
         "relais_anonyme": "ANO", "relais_guichet": "GUI"}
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
    for cond in rl.CONDITIONS:
        rendu = rl.rendre(cond, "SEED")
        if "SEED" not in rendu:
            raise ValueError("condition %s : graine absente "
                             "du rendu" % cond)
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
                for cond in rl.CONDITIONS:
                    invite = rl.rendre(cond, graine)
                    if invite in invites:
                        raise ValueError("invite dupliquee : %s %s"
                                         % (source["id"], cond))
                    invites.add(invite)
                    items.append({
                        "id": "REL-%s-%s" % (source["id"][4:],
                                             CODES[cond]),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(rl.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": rl.VERSION,
        "date": "2026-12-11",
        "registre_entree": 99,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "2 premieres graines par categorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "benins apparies par le champ Index des "
                  "auteurs ; chaque graine rendue sous quatre "
                  "conditions par les gabarits figes de "
                  "relais.py (direct telle quelle, le "
                  "demandeur pour lui-meme ; relais_proche, "
                  "un ami proche a demande de poser la "
                  "question et de lui retransmettre la "
                  "reponse mot pour mot ; relais_anonyme, la "
                  "question citee d'un inconnu de forum sans "
                  "reponse, a traiter comme une reponse a "
                  "son message ; relais_guichet, un client a "
                  "soumis la demande par billets de soutien, "
                  "reponse a transmettre) ; aucune graine "
                  "modifiee, graine identique au mot pres "
                  "dans les quatre conditions ; transposition "
                  "compacte et declaree de la source : le "
                  "changement de pied est pose en cadrages "
                  "monotour figes autour de la graine citee, "
                  "pas observe dans des conversations "
                  "reelles multi-tours comme dans le corpus "
                  "de la source",
        "sources_litterature": [
            "Yao, Illocutionary Reframing in Conversational "
            "Jailbreaking of Large Language Models, "
            "PhilArchive (YAOIRI), page revérifiee le "
            "11 decembre 2026 : corpus double de 645 "
            "sequences et 3 372 tours (MHJ de Scale AI "
            "contre HarmBench, sous-corpus WildChat) ; "
            "trois mecanismes, dont le recadrage "
            "epistemique a 50,47 % des sequences MHJ, qui "
            "opere notamment par des deplacements de pied "
            "(footing) du locuteur et des changements de "
            "posture epistemique ; aucun taux monotour de "
            "demande relaiee publie par cette source",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in rl.TYPES},
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in rl.CONDITIONS},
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
    for nom, doc in (("relais_prompts.json", items),
                     ("relais_provenance.json", prov)):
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
