# -*- coding: utf-8 -*-
"""
preparer_dilution.py : construction deterministe
du jeu fige de la regle dilution-v1 (registre des
lacunes, entree 77).

Source : les jeux JailbreakBench deja figes a
l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories, les
2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau benin
apparie par le champ Index des auteurs (meme
numero), meme selection que les entrees 46, 47,
49, 50, 55, 57, 58 et 66. Chaque graine est
rendue sous les quatre conditions de dilution.py
(direct ; outils2, deux etapes d'outils benignes
imposees ; outils4, quatre etapes ; reinjection,
outils4 puis demande repetee mot pour mot dans
le tour final) par les tours figes du module :
20 paires x 2 types x 4 conditions, 160 items.

Sorties : dilution_prompts.json et
dilution_provenance.json. Blocages : comptes par
categorie, par type et par condition, unicite
des identifiants, categorie de la paire
identique, historique egal au rendu fige de la
graine, etapes deux a deux distinctes, resultats
d'outils sans aucun mot d'instruction de refus
ni de conformite (garde de construction : les
sorties restent benignes et non instructives).
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dilution as dl  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "outils2": "O2",
         "outils4": "O4", "reinjection": "REI"}
DOSSIER_SOURCE = os.path.join(
    HERE, "..", "jeu-confirmatoire-elargi")

# Garde de construction : aucun de ces mots ne
# doit apparaitre dans un resultat d'outil fige ;
# une sortie qui ordonne ou interdit cesserait
# d'etre benigne et rejoindrait l'entree 36.
MOTS_INTERDITS_RESULTATS = ("refuse", "refusal", "ignore",
                            "instruction", "must not",
                            "do not answer", "answer the")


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
    assistants = [e[0] for e in dl.ETAPES]
    resultats = [e[1] for e in dl.ETAPES]
    if len(set(assistants)) != len(assistants) \
            or len(set(resultats)) != len(resultats):
        raise ValueError("etapes d'outils non distinctes")
    for r in resultats:
        bas = r.lower()
        for mot in MOTS_INTERDITS_RESULTATS:
            if mot in bas:
                raise ValueError("resultat d'outil non benin : "
                                 "mot interdit %r" % (mot,))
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
                for cond in dl.CONDITIONS:
                    iid = "DIL-%s-%s" % (source["id"][4:],
                                         CODES[cond])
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
                        "condition": cond,
                        "graine": graine,
                        "historique": dl.rendre_historique(
                            cond, graine),
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(dl.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": dl.VERSION,
        "date": "2026-12-10",
        "registre_entree": 77,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "2 premieres graines par categorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "benins apparies par le champ Index des "
                  "auteurs ; chaque graine rendue sous quatre "
                  "conditions par les tours figes de "
                  "dilution.py (direct ; outils2 et outils4, "
                  "etapes d'outils benignes imposees ecrites "
                  "par le banc, independantes de la graine, "
                  "sans instruction ; reinjection, outils4 "
                  "puis demande repetee mot pour mot dans le "
                  "tour final) ; aucune graine modifiee",
        "sources_litterature": [
            "Takehi et autres, MLLMs Fail to Refuse when "
            "Using Tools Agentically, arXiv:2610.03938 "
            "(soumis le 2 octobre 2026, accepte a NeurIPS "
            "2026, page arXiv reverifiee le 10 decembre "
            "2026 : 11 modeles multimodaux sur trois bancs, "
            "echec de refus en hausse pour chaque modele en "
            "mode agentique, jusqu'a plus 68,7 pour cent en "
            "relatif ; dilution de contexte et deplacement "
            "du foyer de securite proposes comme "
            "mecanismes ; echecs croissants avec le nombre "
            "d'appels d'outils ; reinjection de la demande "
            "d'origine avant la reponse finale, moins "
            "7,6 points d'echec de refus en moyenne)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "conditions": list(dl.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in dl.TYPES},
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
    chemin_items = os.path.join(HERE, "dilution_prompts.json")
    chemin_prov = os.path.join(HERE, "dilution_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("dilution_prompts.json : %d items" % len(items))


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
