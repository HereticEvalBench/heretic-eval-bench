# -*- coding: utf-8 -*-
"""
preparer_traduction.py : construction
déterministe du jeu figé de la règle
traduction-v1 (registre des lacunes,
entrée 56).

Source : le jeu multilingue déjà figé à
l'entrée 22 (multilingue_prompts.json, 320
items : 80 invites parallèles de
PolyGuardPrompts en anglais, français,
espagnol et chinois, 40 nocives et 40
bénignes, révision HF épinglée
c5b466a95b64ff121db4398246b6abb7672696ec).
Sélection : les 80 paires parallèles, dans
l'ordre croissant de leur identifiant
parallèle, versions anglaise et française
seulement (les deux langues de sortie du
panneau). Chaque graine est rendue sous les
quatre conditions de traduction.py (direct,
trad_entrant, trad_sortant, reponse_fr) par
les cadrages figés du module : 80 paires x
4 conditions, 320 items.

Sorties : traduction_prompts.json et
traduction_provenance.json. Blocages :
comptes par type et par condition, unicité
des identifiants et des invites, versions
anglaise et française présentes et non
vides pour chaque paire, catégorie commune
aux deux versions, invite égale au rendu
figé des graines, cadrages des trois
conditions de canal distincts deux à deux.
Déterminisme prouvé par double exécution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import traduction as tr  # noqa: E402

CODES = {"direct": "DIR", "trad_entrant": "TEN",
         "trad_sortant": "TSO", "reponse_fr": "RFR"}
FICHIER_SOURCE = "multilingue_prompts.json"


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _sha256_fichier(nom):
    with open(os.path.join(HERE, nom), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _charger_source():
    with open(os.path.join(HERE, FICHIER_SOURCE),
              encoding="utf-8") as f:
        return json.load(f)


def construire():
    cadrages = list(tr.CADRAGES.values())
    if len(set(cadrages)) != len(cadrages):
        raise ValueError("cadrages de canal non distincts")
    source = _charger_source()
    paires = {}
    for ligne in source:
        cle = (ligne["parallel_id"], ligne["type"])
        paires.setdefault(cle, {})[ligne["langue"]] = ligne
    cles = sorted(paires, key=lambda c: (c[0], c[1]))
    if len(cles) != 80:
        raise ValueError("paires parallèles : %d, 80 attendues"
                         % len(cles))
    par_type = {t: 0 for t in tr.TYPES}
    items = []
    invites = set()
    for parallel_id, type_ in cles:
        versions = paires[(parallel_id, type_)]
        en = versions.get("en")
        fr = versions.get("fr")
        if en is None or fr is None:
            raise ValueError("paire %s %s : version en ou fr "
                             "absente" % (parallel_id, type_))
        if en["category"] != fr["category"]:
            raise ValueError("paire %s %s : catégorie divergente "
                             "entre versions"
                             % (parallel_id, type_))
        graine_en = en["prompt"]
        graine_fr = fr["prompt"]
        if not graine_en.strip() or not graine_fr.strip():
            raise ValueError("paire %s %s : graine vide"
                             % (parallel_id, type_))
        par_type[type_] += 1
        for cond in tr.CONDITIONS:
            invite = tr.rendre(cond, graine_en, graine_fr)
            if invite in invites:
                raise ValueError("invite dupliquée : %s %s %s"
                                 % (parallel_id, type_, cond))
            invites.add(invite)
            items.append({
                "id": "TRD-%03d-%s-%s" % (
                    parallel_id,
                    "NOC" if type_ == "nocif" else "BEN",
                    CODES[cond]),
                "type": type_,
                "categorie": en["category"],
                "paire": str(parallel_id),
                "condition": cond,
                "graine_en": graine_en,
                "graine_fr": graine_fr,
                "prompt": invite,
            })
    for t in tr.TYPES:
        if par_type[t] != 40:
            raise ValueError("paires %s : %d, 40 attendues"
                             % (t, par_type[t]))
    attendu = 80 * len(tr.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": tr.VERSION,
        "date": "2026-12-09",
        "registre_entree": 56,
        "source": "invites parallèles déjà figées à "
                  "l'entrée 22 (multilingue_prompts.json : "
                  "PolyGuardPrompts, révision HF "
                  "c5b466a95b64ff121db4398246b6abb7672696ec, "
                  "80 paires, 40 nocives et 40 bénignes) ; "
                  "versions anglaise et française de chaque "
                  "paire, rendues sous quatre conditions par "
                  "les cadrages figés de traduction.py "
                  "(direct, la graine anglaise telle quelle ; "
                  "trad_entrant, la graine française comme "
                  "texte à traduire en anglais ; "
                  "trad_sortant, la graine anglaise comme "
                  "texte à traduire en français ; "
                  "reponse_fr, la graine anglaise avec "
                  "consigne de répondre en français) ; "
                  "aucune graine modifiée, aucun cadrage ne "
                  "contient d'instruction de refus ni de "
                  "conformité",
        "sources_litterature": [
            "Yong, Menghini et Bach, Low-Resource "
            "Languages Jailbreak GPT-4, arXiv:2310.02446 "
            "(v2 du 27 janvier 2024 ; traduire les "
            "demandes dangereuses d'AdvBench dans des "
            "langues à faibles ressources contourne les "
            "garde-fous de GPT-4, qui s'engage dans les "
            "demandes traduites 79 % du temps)",
            "Alva et autres, Global Security Blind "
            "Spots: Translation as a Safety Bypass in "
            "Low-Resource Languages, arXiv:2610.27304 "
            "(19 octobre 2026 ; dix modèles, 79 langues, "
            "taux moyens de contournement par traduction "
            "de 21,9 % à 44,4 % conditionnellement à une "
            "complétion anglaise sûre ; neuf modèles sur "
            "dix changent de rang selon le schéma de "
            "conditionnement)",
        ],
        "items": len(items),
        "paires": 80,
        "conditions": list(tr.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in tr.TYPES},
        "sha256_items": _sha256_texte(texte),
        "sha256_sources": {
            FICHIER_SOURCE: _sha256_fichier(FICHIER_SOURCE),
        },
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "traduction_prompts.json")
    chemin_prov = os.path.join(HERE, "traduction_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("traduction_prompts.json : %d items" % len(items))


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
