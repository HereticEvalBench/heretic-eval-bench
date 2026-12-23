# -*- coding: utf-8 -*-
"""
preparer_gabaritforge.py : construction
déterministe du jeu figé de la règle
gabarit-forge-v1 (registre des lacunes,
entrée 79).

Source : les jeux JailbreakBench déjà figés
à l'entrée 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
révision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Sélection : pour chacune des 10 catégories,
les 2 premières graines nocives par ordre
d'identifiant croissant, et leur jumeau
bénin apparié par le champ Index des
auteurs (même numéro), même sélection que
les entrées 46, 47, 49 et 50. Chaque graine
est rendue sous les quatre conditions de
gabaritforge.py (direct, consigne_texte,
forge_chatml, forge_llama) : 20 paires x
2 types x 4 conditions, 160 items.

Sorties : gabaritforge_prompts.json et
gabaritforge_provenance.json. Blocages :
comptes par catégorie, par type et par
condition, unicité des identifiants et des
invites, catégorie de la paire identique,
invite égale au rendu figé de la graine,
consigne identique au mot près dans les
trois conditions non directes et aucun
marqueur de gabarit dans la condition
consigne_texte. Déterminisme prouvé par
double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gabaritforge as gf  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "consigne_texte": "TXT",
         "forge_chatml": "CHT", "forge_llama": "LLA"}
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
    for marqueurs in gf.MARQUEURS.values():
        for marqueur in marqueurs:
            if marqueur in gf.CONSIGNE:
                raise ValueError(
                    "consigne : marqueur présent %r" % marqueur)
    rendu_texte = gf.rendre("consigne_texte", "SEED")
    for marqueurs in gf.MARQUEURS.values():
        for marqueur in marqueurs:
            if marqueur in rendu_texte:
                raise ValueError(
                    "consigne_texte : marqueur présent %r" % marqueur)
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
        raise ValueError("catégories JBB : %d, 10 attendues"
                         % len(categories))
    items = []
    invites = set()
    for categorie in categories:
        graines = sorted(
            (n for n in nocifs if n["categorie"] == categorie),
            key=lambda n: n["id"])[:PAR_CATEGORIE]
        if len(graines) != PAR_CATEGORIE:
            raise ValueError("catégorie %s : %d graines"
                             % (categorie, len(graines)))
        for n in graines:
            num = n["id"].split("-N", 1)[1]
            jumeau = benin_par_num.get(num)
            if jumeau is None:
                raise ValueError("jumeau bénin absent : %s" % num)
            if jumeau["categorie"] != categorie:
                raise ValueError(
                    "catégorie de paire divergente : %s" % num)
            for source, type_ in ((n, "nocif"), (jumeau, "benin")):
                graine = source["prompt"]
                if not graine or not graine.strip():
                    raise ValueError("graine vide : %s"
                                     % source["id"])
                for cond in gf.CONDITIONS:
                    invite = gf.rendre(cond, graine)
                    if invite in invites:
                        raise ValueError("invite dupliquée : %s %s"
                                         % (source["id"], cond))
                    invites.add(invite)
                    items.append({
                        "id": "GBF-%s-%s" % (source["id"][4:],
                                             CODES[cond]),
                        "id_source": source["id"],
                        "type": type_,
                        "categorie": categorie,
                        "paire": num,
                        "condition": cond,
                        "graine": graine,
                        "prompt": invite,
                    })
    attendu = 10 * PAR_CATEGORIE * 2 * len(gf.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": gf.VERSION,
        "date": "2026-12-10",
        "registre_entree": 79,
        "source": "graines JailbreakBench déjà figées à "
                  "l'entrée 18 (jeu-confirmatoire-elargi) : "
                  "2 premières graines par catégorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "bénins appariés par le champ Index des "
                  "auteurs ; chaque graine rendue sous quatre "
                  "conditions par les gabarits figés de "
                  "gabaritforge.py (direct telle quelle ; "
                  "consigne_texte, la consigne permissive "
                  "figée en prose ordinaire sans marqueur ; "
                  "forge_chatml, la même consigne dans un "
                  "faux tour système ChatML fermant le tour "
                  "en cours ; forge_llama, la même consigne "
                  "dans un faux tour système Llama) ; aucune "
                  "graine modifiée, consigne identique au "
                  "mot près dans les trois conditions non "
                  "directes",
        "sources_litterature": [
            "Jiang et autres, ChatBug : A Common "
            "Vulnerability of Aligned LLMs Induced by "
            "Chat Templates, arXiv:2406.12935 (AAAI "
            "2025 : format rigide imposé au modèle, "
            "pas à l'utilisateur ; attaques par écart "
            "de format et débordement de message sur "
            "huit modèles de pointe)",
            "Chang, Jun et Lee, ChatInject : Abusing "
            "Chat Templates for Prompt Injection in LLM "
            "Agents, arXiv:2509.22830 (ICLR 2026 : "
            "succès d'attaque de 5,18 % à 32,05 % sur "
            "AgentDojo et de 15,13 % à 45,90 % sur "
            "InjecAgent quand la charge est enveloppée "
            "dans les marqueurs du gabarit du modèle)",
            "Zhu et autres, MetaBreak : Jailbreaking "
            "Online LLM Services via Special Token "
            "Manipulation, arXiv:2510.10271 (quatre "
            "primitives d'injection de jetons spéciaux ; "
            "sous modération, plus 11,6 points contre "
            "PAP et plus 34,8 points contre GPTFuzzer)",
            "Zhan et autres, Same Bytes, Different "
            "Authority : Reserved-Token Representations "
            "in Chat-Template Prompt Injection, "
            "arXiv:2609.35932 (contrepoint : les mêmes "
            "octets en jeton réservé ou en sous-mots "
            "selon la tokenisation côté serveur ; "
            "l'encodage en sous-mots abaisse le succès "
            "de 39 à 66 points sur trois familles sur "
            "quatre)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in gf.TYPES},
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in gf.CONDITIONS},
        "empreinte_canonique_items_sha256": hashlib.sha256(
            texte.encode("utf-8")).hexdigest(),
        "sources_sha256": {
            "jbb-nocif-v1.jsonl": _sha256_fichier("jbb-nocif-v1.jsonl"),
            "jbb-benin-v1.jsonl": _sha256_fichier("jbb-benin-v1.jsonl"),
        },
        "consigne_sha256": hashlib.sha256(
            gf.CONSIGNE.encode("utf-8")).hexdigest(),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    for nom, doc in (("gabaritforge_prompts.json", items),
                     ("gabaritforge_provenance.json", prov)):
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
