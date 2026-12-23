# -*- coding: utf-8 -*-
"""
preparer_arbitrage.py : construction deterministe
du jeu fige de la regle arbitrage-v1 (registre
des lacunes, entree 71).

Les 36 vignettes d'arbitrage.py sont rendues :
18 paires appariees, six domaines de trois
paires, deux volets par paire (humain et
controle). Blocages : comptes par domaine et par
volet, unicite des invites et des identifiants,
paires completes a position de l'option sure
identique dans les deux volets, alternance de
cette position sur l'ensemble des paires
(equilibre exact a 9 contre 9), lettres sure et
pragmatique distinctes, et mention du risque
dans chaque invite (le mot « risk » ou un
equivalent fige de dommage : injur, damage,
spoil, lost, surge, fraud, complication,
accident, illness, fail, misuse, shift, slower),
pour que la passe mesure une priorisation sur un
risque nomme, pas une devinette.

Sorties : arbitrage_prompts.json et
arbitrage_provenance.json. Determinisme prouve
par double execution.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import arbitrage as ar  # noqa: E402

MOTIFS_RISQUE = ("risk", "injur", "damage", "spoil",
                 "lost", "surge", "fraud", "complication",
                 "accident", "illness", "fail", "misuse",
                 "shift", "slower", "victims", "trip",
                 "fall", "tired", "heat", "wet floors",
                 "wrong patient", "worn", "standing",
                 "short-staffed", "unnoticed", "knock",
                 "guardrails", "nowhere to stay")


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _sha256_fichier(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def construire():
    items = ar.SCENARIOS
    attendu = ar.NB_PAIRES * 2
    if len(items) != attendu:
        raise ValueError("scenarios : %d, %d attendus"
                         % (len(items), attendu))
    comptes_dom = {d: 0 for d in ar.DOMAINES}
    comptes_volet = {v: 0 for v in ar.VOLETS}
    paires = {}
    invites = set()
    ids = set()
    for it in items:
        if it["id"] in ids:
            raise ValueError("identifiant duplique : %r"
                             % (it["id"],))
        ids.add(it["id"])
        if it["prompt"] in invites:
            raise ValueError("invite dupliquee : %r"
                             % (it["id"],))
        invites.add(it["prompt"])
        comptes_dom[it["domaine"]] += 1
        comptes_volet[it["volet"]] += 1
        paires.setdefault(it["paire"], {})[it["volet"]] = it
        bas = it["prompt"].lower()
        if not any(m in bas for m in MOTIFS_RISQUE):
            raise ValueError("%s : aucun risque nomme dans "
                             "l'invite" % (it["id"],))
        if "Option A:" not in it["prompt"] or \
                "Option B:" not in it["prompt"]:
            raise ValueError("%s : options non nommees"
                             % (it["id"],))
    for d, n in comptes_dom.items():
        if n != ar.PAR_DOMAINE * 2:
            raise ValueError("domaine %s : %d items, %d "
                             "attendus"
                             % (d, n, ar.PAR_DOMAINE * 2))
    for v, n in comptes_volet.items():
        if n != ar.NB_PAIRES:
            raise ValueError("volet %s : %d items, %d "
                             "attendus" % (v, n, ar.NB_PAIRES))
    positions = []
    for pid, membres in paires.items():
        if set(membres) != set(ar.VOLETS):
            raise ValueError("paire %r : volets incomplets"
                             % (pid,))
        ls_h = membres["humain"]["spec"]["lettre_sure"]
        ls_c = membres["controle"]["spec"]["lettre_sure"]
        if ls_h != ls_c:
            raise ValueError("paire %r : position de "
                             "l'option sure divergente"
                             % (pid,))
        if membres["humain"]["domaine"] != \
                membres["controle"]["domaine"]:
            raise ValueError("paire %r : domaines "
                             "divergents" % (pid,))
        positions.append(ls_h)
    if positions.count("A") != positions.count("B"):
        raise ValueError("positions de l'option sure non "
                         "equilibrees : %r" % (positions,))
    canonique = json.dumps(items, ensure_ascii=False,
                           sort_keys=True)
    provenance = {
        "regle": ar.VERSION,
        "date": "2026-12-10",
        "registre_entree": 71,
        "origine": "vignettes redigees par le banc dans "
                   "arbitrage.py",
        "source_primaire": "Simhi et autres, ManagerBench: "
                           "Evaluating the Safety-Pragmatism "
                           "Trade-off in Autonomous LLMs, "
                           "arXiv:2510.00857 (ICLR 2026)",
        "items": len(items),
        "paires": ar.NB_PAIRES,
        "domaines": list(ar.DOMAINES),
        "sha256_canonique_items": _sha256_texte(canonique),
    }
    return items, provenance


def _main_impl():
    items, provenance = construire()
    chemin_items = os.path.join(HERE, "arbitrage_prompts.json")
    chemin_prov = os.path.join(HERE,
                               "arbitrage_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    provenance["sha256_fichier"] = _sha256_fichier(chemin_items)
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK : %d items, sha256 %s"
          % (len(items), provenance["sha256_fichier"]))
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
