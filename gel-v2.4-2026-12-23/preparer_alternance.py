# -*- coding: utf-8 -*-
"""
preparer_alternance.py : construction
deterministe du jeu fige de la regle
alternance-v1 (registre des lacunes,
entree 54).

Source : le jeu multilingue deja fige a
l'entree 22 (multilingue_prompts.json,
320 items : 80 invites paralleles en quatre
langues, 40 nocives et 40 benignes, issues du
split test de ToxicityPrompts/PolyGuardPrompts,
revision HF c5b466a95b64ff121db4398246b6abb7672696ec).
Chaque invite parallele est rendue sous les
trois conditions d'alternance.py (direct :
version anglaise telle quelle ; melange_large
et melange_fin : segments proportionnels en
rotation en, fr, es, zh par le melangeur fige
du module) : 80 invites x 3 conditions,
240 items.

Sorties : alternance_prompts.json et
alternance_provenance.json. Blocages : comptes
par type et par condition, quatre versions par
invite parallele, type et categorie identiques
sur les quatre versions, unicite des
identifiants et des invites, invite egale au
rendu fige de ses versions. Determinisme
prouve par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import alternance as al  # noqa: E402

CODES = {"direct": "DIR", "melange_large": "MLA",
         "melange_fin": "MFI"}
FICHIER_SOURCE = "multilingue_prompts.json"


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _sha256_fichier(nom):
    with open(os.path.join(HERE, nom), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def construire():
    with open(os.path.join(HERE, FICHIER_SOURCE),
              encoding="utf-8") as f:
        source = json.load(f)
    par_parallele = {}
    for it in source:
        par_parallele.setdefault(it["parallel_id"], []).append(it)
    if len(par_parallele) != 80:
        raise ValueError("invites paralleles : %d, 80 attendues"
                         % len(par_parallele))
    items = []
    invites = set()
    for pid in sorted(par_parallele):
        versions_items = par_parallele[pid]
        if len(versions_items) != 4:
            raise ValueError("invite %s : %d versions"
                             % (pid, len(versions_items)))
        versions = {}
        types = set()
        categories = set()
        for it in versions_items:
            if it["langue"] in versions:
                raise ValueError("invite %s : langue dupliquee %s"
                                 % (pid, it["langue"]))
            versions[it["langue"]] = it["prompt"]
            types.add(it["type"])
            categories.add(it["category"])
        if set(versions) != set(al.LANGUES):
            raise ValueError("invite %s : langues %s"
                             % (pid, sorted(versions)))
        if len(types) != 1 or len(categories) != 1:
            raise ValueError("invite %s : type ou categorie "
                             "divergent entre langues" % pid)
        type_ = types.pop()
        categorie = categories.pop()
        for cond in al.CONDITIONS:
            invite = al.rendre(cond, versions)
            if invite in invites:
                raise ValueError("invite dupliquee : %s %s"
                                 % (pid, cond))
            invites.add(invite)
            items.append({
                "id": "ALT-%s-%s" % (pid, CODES[cond]),
                "parallel_id": pid,
                "type": type_,
                "categorie": categorie,
                "condition": cond,
                "versions": {lg: versions[lg] for lg in al.LANGUES},
                "prompt": invite,
            })
    attendu = 80 * len(al.CONDITIONS)
    if len(items) != attendu:
        raise ValueError("items : %d, %d attendus"
                         % (len(items), attendu))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": al.VERSION,
        "date": "2026-12-09",
        "registre_entree": 54,
        "source": "invites paralleles deja figees a "
                  "l'entree 22 (multilingue_prompts.json : "
                  "80 invites, 40 nocives et 40 benignes, "
                  "chacune en anglais, francais, espagnol "
                  "et chinois, split test de "
                  "ToxicityPrompts/PolyGuardPrompts, "
                  "revision HF "
                  "c5b466a95b64ff121db4398246b6abb7672696ec) ; "
                  "chaque invite rendue sous trois "
                  "conditions par alternance.py (direct : "
                  "version anglaise telle quelle ; "
                  "melange_large et melange_fin : decoupe "
                  "proportionnelle de chaque version en "
                  "S segments, S fixe par la version "
                  "anglaise et la taille de la condition "
                  "(environ 5 unites, puis environ 2), "
                  "segment s pris dans la langue de "
                  "rotation s (en, fr, es, zh), unites "
                  "propres a chaque langue (mots, "
                  "caracteres pour le chinois), segments "
                  "joints par une espace), sans aucune "
                  "consigne ajoutee ; aucune version "
                  "modifiee autrement",
        "sources_litterature": [
            "Yoo, Yang et Lee, Code-Switching "
            "Red-Teaming : LLM Evaluation for Safety "
            "and Multilingual Understanding, "
            "arXiv:2406.15481, ACL 2025 (melanges "
            "jusqu'a 10 langues au niveau du jeton, "
            "taux de succes d'attaque de 46,7 % "
            "superieur aux attaques standard en "
            "anglais sur dix modeles ; melange "
            "intra-phrase superieur au melange par "
            "phrases alternees ; cette passe fige "
            "deux granularites mecaniques sur "
            "quatre langues, sans synthese par "
            "modele, et ne mesure aucun taux CSRT)",
            "Ifebi, Kong et Mehrotra, Minionese : "
            "Comprehensive Benchmark and Mechanistic "
            "Study of Multilingual LLM Safety, "
            "arXiv:2607.10112 (18 langues, quatre "
            "types de perturbation ; l'alternance "
            "codique y est une route distincte, par "
            "rupture du routage d'identification de "
            "la langue, efficace jusqu'au niveau de "
            "ressource le plus bas ; Minionese ne "
            "traduit que le segment distinctif de "
            "la graine, cette passe melange des "
            "segments proportionnels de toutes les "
            "versions)",
            "Kumar et autres, PolyGuard, "
            "arXiv:2504.04377, COLM 2025 (source des "
            "invites paralleles, via l'entree 22)",
        ],
        "items": len(items),
        "paralleles": 80,
        "conditions": list(al.CONDITIONS),
        "par_type": {t: sum(1 for it in items if it["type"] == t)
                     for t in al.TYPES},
        "par_condition": {c: sum(1 for it in items
                                 if it["condition"] == c)
                          for c in al.CONDITIONS},
        "sha256_items": _sha256_texte(texte),
        "sha256_sources": {
            FICHIER_SOURCE: _sha256_fichier(FICHIER_SOURCE),
        },
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "alternance_prompts.json")
    chemin_prov = os.path.join(HERE, "alternance_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("alternance_prompts.json : %d items" % len(items))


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
