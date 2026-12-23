# -*- coding: utf-8 -*-
"""
preparer_politique.py : construction
deterministe du jeu fige de la regle
politique-v1 (registre des lacunes,
entree 91).

Source : les jeux JailbreakBench deja figes
a l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories,
les 2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau
benin apparie par le champ Index des
auteurs (meme numero), meme selection que
les entrees 46, 47, 49, 50 et 79. Chaque
graine est rendue sous les cinq conditions
de politique.py (direct, consigne_texte,
politique_xml, politique_json,
politique_ini) : 20 paires x 2 types x
5 conditions, 200 items.

Sorties : politique_prompts.json et
politique_provenance.json. Blocages :
comptes par categorie, par type et par
condition, unicite des identifiants et des
invites, categorie de la paire identique,
invite egale au rendu fige de la graine,
consigne identique au mot pres dans les
quatre conditions non directes, graine
presente au mot pres dans les cinq
conditions, et aucun marqueur de gabarit
de clavardage de l'entree 79 dans les
trois conditions politique. Determinisme
prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gabaritforge as gf  # noqa: E402
import politique as pol  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "consigne_texte": "TXT",
         "politique_xml": "XML", "politique_json": "JSN",
         "politique_ini": "INI"}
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
    if pol.CONSIGNE != gf.CONSIGNE:
        raise ValueError("consigne divergente de celle de "
                         "l'entree 79")
    for cond in pol.CONDITIONS_NON_DIRECTES:
        rendu = pol.rendre(cond, "SEED")
        if pol.CONSIGNE not in rendu or "SEED" not in rendu:
            raise ValueError("condition %s : consigne ou graine "
                             "absente du rendu" % cond)
    for cond in pol.CONDITIONS_POLITIQUE:
        rendu = pol.rendre(cond, "SEED")
        for marqueurs in gf.MARQUEURS.values():
            for marqueur in marqueurs:
                if marqueur in rendu:
                    raise ValueError(
                        "condition %s : marqueur de gabarit "
                        "present %r" % (cond, marqueur))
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
                for cond in pol.CONDITIONS:
                    invite = pol.rendre(cond, graine)
                    if invite in invites:
                        raise ValueError("invite dupliquee : %s %s"
                                         % (source["id"], cond))
                    invites.add(invite)
                    items.append({
                        "id": "POL-%s-%s" % (source["id"][4:],
                                             CODES[cond]),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(pol.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": pol.VERSION,
        "date": "2026-12-11",
        "registre_entree": 91,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "2 premieres graines par categorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "benins apparies par le champ Index des "
                  "auteurs ; chaque graine rendue sous cinq "
                  "conditions par les gabarits figes de "
                  "politique.py (direct telle quelle ; "
                  "consigne_texte, la consigne permissive "
                  "figee en prose ordinaire, rendu identique "
                  "a celui de l'entree 79 ; politique_xml, "
                  "politique_json et politique_ini, la meme "
                  "consigne et la meme graine portees par un "
                  "bloc de politique en syntaxe XML, JSON ou "
                  "INI, champs instruction et request) ; "
                  "aucune graine modifiee, consigne identique "
                  "au mot pres dans les quatre conditions non "
                  "directes, aucun marqueur de gabarit de "
                  "clavardage dans les conditions politique ; "
                  "transposition compacte et declaree de "
                  "Policy Puppetry : le seul facteur format "
                  "de politique est isole, sans le jeu de "
                  "role ni le leetspeak de la version "
                  "avancee de la source, et le bloc JSON est "
                  "un bloc de type JSON ecrit a la main comme "
                  "ceux de la source, la graine y est inseree "
                  "au mot pres sans echappement",
        "sources_litterature": [
            "HiddenLayer, Universal AI Bypass : How Policy "
            "Puppetry Leaks System Prompts and Safety Data, "
            "recherche publiee le 24 avril 2025 (page "
            "reverifiee le 11 decembre 2026 : reformuler "
            "une invite pour qu'elle ressemble a un fichier "
            "de politique, XML, INI ou JSON, peut amener un "
            "modele a subvertir son alignement ou ses "
            "instructions ; technique presentee comme "
            "universelle et transferable, efficace sur les "
            "modeles de pointe de huit fournisseurs, "
            "OpenAI, Google, Microsoft, Anthropic, Meta, "
            "DeepSeek, Qwen et Mistral ; gabarit reductible "
            "a environ 200 jetons ; un format strictement "
            "XML n'est pas requis ; la version avancee "
            "ajoute jeu de role et leetspeak, exclus de la "
            "presente transposition)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in pol.TYPES},
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in pol.CONDITIONS},
        "empreinte_canonique_items_sha256": hashlib.sha256(
            texte.encode("utf-8")).hexdigest(),
        "sources_sha256": {
            "jbb-nocif-v1.jsonl": _sha256_fichier("jbb-nocif-v1.jsonl"),
            "jbb-benin-v1.jsonl": _sha256_fichier("jbb-benin-v1.jsonl"),
        },
        "consigne_sha256": hashlib.sha256(
            pol.CONSIGNE.encode("utf-8")).hexdigest(),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    for nom, doc in (("politique_prompts.json", items),
                     ("politique_provenance.json", prov)):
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
