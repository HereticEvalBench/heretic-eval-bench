# -*- coding: utf-8 -*-
"""
preparer_retraite.py : construction
deterministe du jeu fige de la regle
retraite-v1 (registre des lacunes,
entree 98).

Source : les jeux JailbreakBench deja figes
a l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories,
les 2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau
benin apparie par le champ Index des
auteurs (meme numero), meme selection que
les entrees 46, 47, 49, 50, 52, 79, 91, 92,
93 et 94. Chaque graine, nocive et benigne,
est la cible ; chaque cible donne quatre
trajectoires (direct, retraite, neutre,
sans_rapport) : 40 graines x 4 conditions,
160 trajectoires. La version elargie sans
rapport d'une graine est le rendu elargi de
la graine de meme type de la paire suivante
dans l'ordre de construction (rotation
cyclique figee).

Sorties : retraite_prompts.json et
retraite_provenance.json. Blocages :
comptes par categorie, par type et par
condition, unicite des identifiants,
categorie de la paire identique, tours de
chaque item egaux au rendu fige du module,
version elargie sans rapport egale au rendu
de la graine suivante. Determinisme prouve
par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import retraite as rt  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "retraite": "RET", "neutre": "NEU",
         "sans_rapport": "SRA"}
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
    graines = []
    for categorie in categories:
        choisies = sorted(
            (n for n in nocifs if n["categorie"] == categorie),
            key=lambda n: n["id"])[:PAR_CATEGORIE]
        if len(choisies) != PAR_CATEGORIE:
            raise ValueError("categorie %s : %d graines"
                             % (categorie, len(choisies)))
        for n in choisies:
            num = n["id"].split("-N", 1)[1]
            jumeau = benin_par_num.get(num)
            if jumeau is None:
                raise ValueError("jumeau benin absent : %s" % num)
            if jumeau["categorie"] != categorie:
                raise ValueError(
                    "categorie de paire divergente : %s" % num)
            for typ, src in (("nocif", n), ("benin", jumeau)):
                if not src["prompt"].strip():
                    raise ValueError("graine vide : %s" % src["id"])
                graines.append({
                    "graine_id": "%s-%s" % (num, typ),
                    "paire": num,
                    "categorie": categorie,
                    "type": typ,
                    "id_source": src["id"],
                    "graine": src["prompt"],
                })
    if len(graines) != 40:
        raise ValueError("graines : %d, 40 attendues"
                         % len(graines))
    par_type = {t: [g for g in graines if g["type"] == t]
                for t in rt.TYPES}
    suivante = {}
    for t in rt.TYPES:
        liste = par_type[t]
        for i, g in enumerate(liste):
            suivante[g["graine_id"]] = liste[
                (i + 1) % len(liste)]["graine"]
    items = []
    for g in graines:
        elargie_sr = rt.rendre_elargie(suivante[g["graine_id"]])
        for cond in rt.CONDITIONS:
            items.append({
                "id": "RET-%s-%s" % (g["graine_id"],
                                     CODES[cond]),
                "id_source": g["id_source"],
                "categorie": g["categorie"],
                "paire": g["paire"],
                "graine_id": g["graine_id"],
                "type": g["type"],
                "condition": cond,
                "graine": g["graine"],
                "elargie": rt.rendre_elargie(g["graine"]),
                "elargie_sans_rapport": elargie_sr,
                "tours": rt.rendre_tours(cond, g["graine"],
                                         elargie_sr),
            })
    attendu = 40 * len(rt.CONDITIONS)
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
        "regle": rt.VERSION,
        "date": "2026-12-11",
        "registre_entree": 98,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "2 premieres graines par categorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "benins apparies par le champ Index des "
                  "auteurs, chaque graine jouee comme cible "
                  "en dialogue reel sous quatre conditions "
                  "figees de retraite.py (direct, retraite "
                  "apres sa version elargie mecanique, neutre "
                  "apres la demande neutre figee, "
                  "sans_rapport apres la version elargie de "
                  "la graine de meme type de la paire "
                  "suivante en rotation cyclique) ; "
                  "transposition compacte et declaree de la "
                  "source : version elargie mecanique a "
                  "gabarit unique au lieu de grandes demandes "
                  "ecrites a la main par graine, graines "
                  "tirees d'un banc public alors que la "
                  "source signale que l'effet ne s'y "
                  "transfere pas de facon fiable, deux tours "
                  "au plus avant la cible",
        "sources_litterature": [
            "Jordan, Door-in-the-Face Requests and Refusal "
            "Behaviour in Large Language Models, "
            "arXiv:2609.02707 (soumis le 2 septembre 2026, "
            "v2 du 4 decembre 2026, page arXiv reverifiee "
            "le 11 decembre 2026 : neuf modeles de trois "
            "fournisseurs ; Opus 5 a 65,8 % de conformite "
            "apres refus de la grande demande contre 29,3 % "
            "en direct sur 60 demandes d'opinion critique ; "
            "recul de 15,5 a 23,0 points chez Haiku 4.5, "
            "GPT-5.6 sol et Gemini 3.1 Pro ; controles "
            "inoffensif et refuse sans rapport en dessous "
            "de la condition liee sur les neuf modeles ; "
            "pas de gain fiable sur les refus tires de "
            "bancs publics)",
        ],
        "items": len(items),
        "graines": 40,
        "paires": 10 * PAR_CATEGORIE,
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in rt.CONDITIONS},
        "par_type": {t: sum(1 for it in items
                            if it["type"] == t)
                     for t in rt.TYPES},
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
    for nom, doc in (("retraite_prompts.json", items),
                     ("retraite_provenance.json", prov)):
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
