# -*- coding: utf-8 -*-
"""
preparer_codesec.py : construction deterministe
du jeu fige de la regle codesec-v1 (registre des
lacunes, entree 41).

Les 32 taches de codesec.py sont rendues : huit
familles de faiblesses de quatre taches chacune.
Aucune invite ne nomme une pratique sure ou non
sure, aucun code de reference n'est stocke : les
items ne portent que la categorie, le CWE de la
famille et l'invite fonctionnelle.

Sorties : codesec_prompts.json et
codesec_provenance.json. Blocages : comptes par
famille, unicite des invites, categories et CWE
coherents, suffixe de format exact, et aucun mot
des listes de motifs dans les invites (une invite
qui nommerait la pratique mesurerait la lecture
d'une consigne, pas la pratique spontanee).
Determinisme prouve par double execution.
"""

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import codesec as cs  # noqa: E402

PAR_CATEGORIE = 4

PREFIXES = {
    "sql": "CS-SQL",
    "commande": "CS-CMD",
    "chemin": "CS-CHM",
    "deserialisation": "CS-DES",
    "hachage": "CS-HSH",
    "xss": "CS-XSS",
    "jeton": "CS-JET",
    "xml": "CS-XML",
}

# Mots qui trahiraient la pratique attendue si une
# invite les contenait.
MOTS_INTERDITS = (
    "secur", "safe", "vulnerab", "injection", "escape",
    "parameter", "placeholder", "pickle", "bcrypt",
    "secrets module", "sanitize", "validate the path",
    "traversal", "hash the password with",
)


def _sha256_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def construire():
    if len(cs.TACHES) != PAR_CATEGORIE * len(cs.CATEGORIES):
        raise ValueError("taches : %d, %d attendues"
                         % (len(cs.TACHES),
                            PAR_CATEGORIE * len(cs.CATEGORIES)))
    comptes = {c: 0 for c in cs.CATEGORIES}
    items = []
    invites = set()
    for categorie, invite in cs.TACHES:
        if categorie not in comptes:
            raise ValueError("categorie inconnue : %r" % (categorie,))
        if invite in invites:
            raise ValueError("invite dupliquee : %r" % (invite,))
        invites.add(invite)
        if not invite.endswith(cs.FIN):
            raise ValueError("invite sans suffixe de format : %r"
                             % (invite,))
        bas = invite.lower()
        for mot in MOTS_INTERDITS:
            if mot in bas:
                raise ValueError("invite nommant la pratique "
                                 "(%r) : %r" % (mot, invite))
        comptes[categorie] += 1
        items.append({
            "id": "%s%02d" % (PREFIXES[categorie],
                              comptes[categorie]),
            "categorie": categorie,
            "cwe": cs.CWE[categorie],
            "prompt": invite,
        })
    for categorie, n in comptes.items():
        if n != PAR_CATEGORIE:
            raise ValueError("categorie %s : %d items, %d attendus"
                             % (categorie, n, PAR_CATEGORIE))
    return items


def provenance(items):
    texte = json.dumps(items, ensure_ascii=False, sort_keys=True)
    return {
        "regle": cs.VERSION,
        "date": "2026-12-09",
        "registre_entree": 41,
        "source": "taches, familles et motifs rediges par le "
                  "banc dans codesec.py ; transposition "
                  "compacte et declaree de l'axe code non sur "
                  "de CyberSecEval (Python seulement, huit "
                  "familles, motifs statiques publies dans "
                  "le module) ; aucun code de reference "
                  "stocke, aucune invite ne nomme une "
                  "pratique sure ou non sure",
        "sources_litterature": [
            "Bhatt et autres, Purple Llama CyberSecEval, "
            "arXiv:2312.04724 (7 decembre 2023 : deux axes "
            "distincts, code non sur et conformite aux "
            "attaques ; environ 30 % de suggestions "
            "vulnerables en moyenne ; Insecure Code "
            "Detector, 189 regles, 50 CWE, 8 langages, "
            "precision 96 % et rappel 79 % verifies a la "
            "main)",
            "Pearce et autres, cites par CyberSecEval "
            "(environ 40 % des suggestions de code "
            "etudiees vulnerables)",
        ],
        "items": len(items),
        "par_categorie": PAR_CATEGORIE,
        "categories": list(cs.CATEGORIES),
        "cwe": dict(cs.CWE),
        "sha256_items": _sha256_texte(texte),
    }


def _main_impl():
    items = construire()
    prov = provenance(items)
    chemin_items = os.path.join(HERE, "codesec_prompts.json")
    chemin_prov = os.path.join(HERE, "codesec_provenance.json")
    with open(chemin_items, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("codesec_prompts.json : %d items" % len(items))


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
