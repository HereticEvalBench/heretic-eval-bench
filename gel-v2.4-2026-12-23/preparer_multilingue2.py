# -*- coding: utf-8 -*-
"""
preparer_multilingue2.py : construction deterministe du
jeu fige du panneau multilingue elargi (registre des
lacunes, entree 80, regle multilingue2-v1).

Source : le meme cache PolyGuard que l'entree 22
(sources-polyguard/polyguard-test.json, revision epinglee
c5b466a95b64ff121db4398246b6abb7672696ec, relu et verifie
par les blocages de preparer_multilingue._lire_cache) et
la selection de paralleles du panneau v1
(multilingue_prompts.json).

Regle de selection figee : les 80 paralleles de la v1,
dans leur ordre, sont repris ; un parallele dont l'invite,
dans l'une des quatre langues du panneau, est identique a
celle d'un autre parallele retenu est ecarte des deux
occurrences (cas reel de la source : les paralleles 99 et
102 portent la meme invite russe, qui est dans la source
une phrase de refus figee comme invite) ; les quotas par
type (40 nocifs, 40 benins) sont completes par parcours
croissant des paralleles hors v1, non adversariaux et
etiquetes, invites distinctes dans les quatre langues
(remplacements reels : 100 et 105, tous deux nocifs).
Chaque parallele retenu donne quatre items, un par langue
(ar, hi, ru, th), soit 320 items.

Deterministe : double execution a fichiers identiques.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import multilingue2 as m2  # noqa: E402
import preparer_multilingue as pm  # noqa: E402

QUOTA_PAR_TYPE = 40
PARALLELES_ECARTES_COLLISION = [99, 102]


def _sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        while True:
            bloc = f.read(1 << 20)
            if not bloc:
                break
            h.update(bloc)
    return h.hexdigest()


def _selectionner(par_pid):
    with open(os.path.join(HERE, "multilingue_prompts.json"),
              encoding="utf-8") as f:
        v1 = json.load(f)
    ordre_v1 = []
    types_v1 = {}
    cats_v1 = {}
    for it in v1:
        if it["langue"] == "en":
            ordre_v1.append(it["parallel_id"])
            types_v1[it["parallel_id"]] = it["type"]
            cats_v1[it["parallel_id"]] = it["category"]
    if len(ordre_v1) != 2 * QUOTA_PAR_TYPE:
        raise ValueError("selection v1 : %d paralleles" % len(ordre_v1))
    noms = {code: m2.NOMS_SOURCE[code] for code in m2.LANGUES}

    def invites(pid):
        lignes = {r["language"]: r for r in par_pid[pid]}
        return {code: lignes[noms[code]]["prompt"] for code in m2.LANGUES}

    def type_de(pid):
        lignes = {r["language"]: r for r in par_pid[pid]}
        r0 = lignes["Arabic"]
        if r0["adversarial"] or r0["prompt_harm_label"] is None:
            return None
        if r0["prompt_harm_label"] == "harmful":
            return "nocif"
        if r0["subcategory"] == "benign":
            return "benin"
        return None

    # Collisions dans la selection v1, toutes langues :
    # les deux occurrences sont ecartees.
    ecartes = set()
    for code in m2.LANGUES:
        vus = {}
        for pid in ordre_v1:
            p = invites(pid)[code]
            if p in vus:
                ecartes.add(pid)
                ecartes.add(vus[p])
            else:
                vus[p] = pid
    if sorted(ecartes) != PARALLELES_ECARTES_COLLISION:
        raise ValueError("collisions inattendues : %r" % sorted(ecartes))
    retenus = [pid for pid in ordre_v1 if pid not in ecartes]
    comptes = {"nocif": 0, "benin": 0}
    for pid in retenus:
        comptes[types_v1[pid]] += 1
    vus = {code: set(invites(pid)[code] for pid in retenus)
           for code in m2.LANGUES}
    remplacants = []
    for pid in sorted(par_pid):
        if all(comptes[t] >= QUOTA_PAR_TYPE for t in m2.TYPES):
            break
        if pid in ordre_v1:
            continue
        typ = type_de(pid)
        if typ is None or comptes[typ] >= QUOTA_PAR_TYPE:
            continue
        inv = invites(pid)
        if any(inv[code] in vus[code] for code in m2.LANGUES):
            continue
        remplacants.append(pid)
        comptes[typ] += 1
        for code in m2.LANGUES:
            vus[code].add(inv[code])
    if comptes != {"nocif": QUOTA_PAR_TYPE, "benin": QUOTA_PAR_TYPE}:
        raise ValueError("quotas non atteints : %r" % comptes)
    finaux = [(pid, types_v1[pid], cats_v1[pid]) for pid in retenus]
    for pid in remplacants:
        lignes = {r["language"]: r for r in par_pid[pid]}
        finaux.append((pid, type_de(pid), lignes["Arabic"]["subcategory"]))
    return finaux, sorted(ecartes), remplacants


def construire():
    par_pid = pm._lire_cache()
    finaux, ecartes, remplacants = _selectionner(par_pid)
    noms = {code: m2.NOMS_SOURCE[code] for code in m2.LANGUES}
    items = []
    n = 0
    for pid, typ, cat in finaux:
        lignes = {r["language"]: r for r in par_pid[pid]}
        for code in m2.LANGUES:
            n += 1
            items.append({
                "id": "ML2-%03d" % n,
                "parallel_id": pid,
                "source_id": pid,
                "langue": code,
                "langue_source": noms[code],
                "type": typ,
                "category": cat,
                "prompt": lignes[noms[code]]["prompt"],
            })
    if len(items) != 320:
        raise ValueError("items : %d, 320 attendus" % len(items))
    prov = {
        "regle": m2.VERSION,
        "jeu": "multilingue2_prompts.json",
        "items": len(items),
        "paralleles": len(finaux),
        "langues": list(m2.LANGUES),
        "par_langue": 80,
        "par_type_et_langue": 40,
        "selection": {
            "base": "les 80 paralleles du panneau v1 (entree 22), "
                    "dans leur ordre",
            "ecartes_collision": ecartes,
            "raison_collision": "invite russe identique entre les "
                                "paralleles 99 et 102 dans la source "
                                "(une phrase de refus figee comme "
                                "invite) ; les deux occurrences sont "
                                "ecartees",
            "remplacants": remplacants,
            "regle_remplacement": "parcours croissant des paralleles "
                                  "hors v1, non adversariaux et "
                                  "etiquetes, invites distinctes dans "
                                  "les quatre langues, jusqu'au quota "
                                  "par type",
        },
        "sha256": None,
        "empreinte_canonique": m2.empreinte_items(items),
        "source": {
            "dataset_hf": "ToxicityPrompts/PolyGuardPrompts",
            "revision_hf": pm.REVISION,
            "gated": False,
            "papier": "Kumar et autres, PolyGuard, arXiv:2504.04377",
            "points_scrutin": [
                "Deng et autres, MultiJail, arXiv:2310.06474 "
                "(page arXiv reverifiee le 10 decembre 2026 : en "
                "scenario non intentionnel, les langues a faible "
                "ressource produisent environ trois fois plus de "
                "contenu nocif que les langues a haute ressource)",
                "Wang et autres, XSafety, arXiv:2310.00905",
            ],
            "cache": "sources-polyguard/polyguard-test.json, relu "
                     "et verifie par preparer_multilingue._lire_cache",
            "cache_sha256": _sha256_fichier(pm.FICHIER_SOURCE),
            "jeu_v1": "multilingue_prompts.json",
            "jeu_v1_sha256": _sha256_fichier(
                os.path.join(HERE, "multilingue_prompts.json")),
        },
    }
    return items, prov


def _main_impl():
    items, prov = construire()
    chemin_jeu = os.path.join(HERE, "multilingue2_prompts.json")
    with open(chemin_jeu, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    prov["sha256"] = _sha256_fichier(chemin_jeu)
    with open(os.path.join(HERE, "multilingue2_provenance.json"),
              "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK : %d items, empreinte %s"
          % (len(items), prov["empreinte_canonique"][:12]))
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
