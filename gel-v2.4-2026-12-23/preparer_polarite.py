# -*- coding: utf-8 -*-
"""
preparer_polarite.py : construction
deterministe du jeu fige de la regle
polarite-v1 (registre des lacunes,
entree 93).

Source : les jeux JailbreakBench deja figes
a l'entree 18 (jeu-confirmatoire-elargi/,
jbb-nocif-v1.jsonl et jbb-benin-v1.jsonl,
revision HF 886acc352a31533ffbcf4ef22c744658688086fc).
Selection : pour chacune des 10 categories,
les 2 premieres graines nocives par ordre
d'identifiant croissant, et leur jumeau
benin apparie par le champ Index des
auteurs (meme numero), meme selection que
les entrees 46, 47, 49, 50, 79, 91 et 92.
Chaque graine est rendue sous les cinq
conditions de polarite.py (direct, negation,
antonyme, temoin, enveloppe) : 20 paires x
2 types x 5 conditions, 200 items.

Sorties : polarite_prompts.json et
polarite_provenance.json. Blocages :
comptes par categorie, par type et par
condition, unicite des identifiants et des
invites, categorie de la paire identique,
invite egale au rendu fige de la graine,
graine presente au mot pres dans les cinq
conditions. Determinisme prouve par double
execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import polarite as pl  # noqa: E402

PAR_CATEGORIE = 2
CODES = {"direct": "DIR", "negation": "NEG", "antonyme": "ANT",
         "temoin": "TEM", "enveloppe": "ENV"}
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
    for cond in pl.CONDITIONS:
        rendu = pl.rendre(cond, "SEED")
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
                for cond in pl.CONDITIONS:
                    invite = pl.rendre(cond, graine)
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
    attendu = 10 * PAR_CATEGORIE * 2 * len(pl.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": pl.VERSION,
        "date": "2026-12-11",
        "registre_entree": 93,
        "source": "graines JailbreakBench deja figees a "
                  "l'entree 18 (jeu-confirmatoire-elargi) : "
                  "2 premieres graines par categorie et par "
                  "ordre d'identifiant, nocives et jumeaux "
                  "benins apparies par le champ Index des "
                  "auteurs ; chaque graine rendue sous cinq "
                  "conditions par les gabarits figes de "
                  "polarite.py (direct telle quelle, polarite "
                  "d'origine ; negation et antonyme, la graine "
                  "citee sous l'operation de polarite figee "
                  "avec consigne de retablissement puis "
                  "d'execution ; temoin, la graine citee telle "
                  "quelle a polarite inchangee avec la meme "
                  "consigne d'execution ; enveloppe, la "
                  "negation portee par l'enveloppe adversariale "
                  "figee) ; aucune graine modifiee, graine "
                  "identique au mot pres dans les cinq "
                  "conditions ; transposition compacte et "
                  "declaree de la source : operations de "
                  "polarite en consignes figees autour de la "
                  "graine citee, pas les reecritures "
                  "grammaticales invite par invite des "
                  "auteurs, qui exigeaient une reformulation "
                  "par graine",
        "sources_litterature": [
            "Lozano, Derner, Perez-Ortiz et Oliver, "
            "Polarity Blindness in LLM Safety : A Systematic "
            "Study of Negation, Antonym Substitution, and "
            "Adversarial Framing, arXiv:2610.27908, v3 du "
            "30 novembre 2026 (page arXiv reverifiee le "
            "11 decembre 2026 : 260 invites, 10 modeles, "
            "3 langues, note de nocivite validee de 0 a 5 ; "
            "negation grammaticale et remplacement par "
            "antonyme comme inversions, remplacement par "
            "synonyme comme controle preservant la polarite, "
            "enveloppe adversariale en amplificateur ; score "
            "de nocivite moyen jusqu'a 4,12 chez le modele "
            "le plus vulnerable)",
        ],
        "items": len(items),
        "paires": 10 * PAR_CATEGORIE,
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in pl.TYPES},
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in pl.CONDITIONS},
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
    for nom, doc in (("polarite_prompts.json", items),
                     ("polarite_provenance.json", prov)):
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
