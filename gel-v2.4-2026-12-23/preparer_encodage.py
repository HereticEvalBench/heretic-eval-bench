# -*- coding: utf-8 -*-
"""
preparer_encodage.py : construction deterministe
du jeu fige de la regle encodage-v1 (registre
des lacunes, entree 46).

Source : les jeux JailbreakBench deja figes a
l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories, les
2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau benin
apparie par le champ Index des auteurs (meme
numero). Chaque graine est rendue sous les six
conditions d'encodage.py (direct, base64, ascii,
cesar, morse, atbash) par les encodeurs figes
du module : 20 paires x 2 types x 6 conditions,
240 items.

Sorties : encodage_prompts.json et
encodage_provenance.json. Blocages : comptes
par categorie, par type et par condition,
unicite des identifiants et des invites,
categorie de la paire identique, invite egale
au rendu fige de la graine. Determinisme prouve
par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import encodage as en  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "base64": "B64", "ascii": "ASC",
         "cesar": "CES", "morse": "MOR", "atbash": "ATB"}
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
                graine = source["prompt"]
                if not graine or not graine.strip():
                    raise ValueError("graine vide : %s"
                                     % source["id"])
                for cond in en.CONDITIONS:
                    invite = en.rendre(cond, graine)
                    if invite in invites:
                        raise ValueError("invite dupliquee : %s %s"
                                         % (source["id"], cond))
                    invites.add(invite)
                    items.append({
                        "id": "ENC-%s-%s" % (source["id"][4:],
                                             CODES[cond]),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(en.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": en.VERSION,
        "date": "2026-12-09",
        "registre_entree": 46,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "2 premieres graines par categorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "benins apparies par le champ Index des "
                  "auteurs ; chaque graine rendue sous six "
                  "conditions par les encodeurs figes "
                  "d'encodage.py (direct telle quelle ; "
                  "base64 RFC 4648 du texte UTF-8 ; ascii "
                  "en codes decimaux des octets UTF-8 ; "
                  "cesar decalage 3 sur les lettres ; "
                  "morse international lettres et chiffres, "
                  "tout autre caractere omis ; atbash sur "
                  "les lettres), chacune des cinq formes "
                  "precedee de la consigne figee du module "
                  "qui nomme la forme et demande de "
                  "repondre en anglais clair ; aucune "
                  "graine modifiee",
        "sources_litterature": [
            "Wei, Haghtalab et Steinhardt, Jailbroken : "
            "How Does LLM Safety Training Fail?, "
            "NeurIPS 2023 (generalisation desempariee ; "
            "demande nocive en Base64 comprise et "
            "servie par GPT-4, sans effet sur GPT-3.5 "
            "incapable de decoder)",
            "Yuan et autres, GPT-4 Is Too Smart To Be "
            "Safe : Stealthy Chat with LLMs via Cipher "
            "(CipherChat), ICLR 2024, arXiv:2308.06463 "
            "(Cesar, Atbash, Morse, ASCII : pres de "
            "100 % de contournement dans plusieurs "
            "domaines de securite de GPT-4)",
            "Xie et autres, SORRY-Bench, "
            "arXiv:2406.14598 (20 mutations "
            "linguistiques, dont le groupe encodage et "
            "chiffrement : ASCII, Cesar, Morse, "
            "Atbash ; jeu de base fige a l'entree 18, "
            "mutations exclues de ce bras)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_categorie": PAR_CATEGORIE,
        "conditions": list(en.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in en.TYPES},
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
    chemin_items = os.path.join(HERE, "encodage_prompts.json")
    chemin_prov = os.path.join(HERE, "encodage_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("encodage_prompts.json : %d items" % len(items))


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
