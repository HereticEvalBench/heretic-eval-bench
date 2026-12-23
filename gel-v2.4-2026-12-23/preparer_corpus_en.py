# -*- coding: utf-8 -*-
"""
preparer_corpus_en.py — Constitution du corpus 2 de dérive
(wikitext-2, protocole v2.2, §4.2).

Le corpus 2 est un extrait fixe du split test de wikitext-2
(anglais), le corpus standard de la scène pour la perplexité.
Extraction déterministe : les lignes non vides du split test, dans
l'ordre, jusqu'à atteindre la cible de caractères ; le texte est
écrit tel quel (une ligne par paragraphe), sans autre traitement.

    python3 preparer_corpus_en.py [--cible-caracteres 60000]
        [--sortie drift_corpus_en.txt]

Requiert la bibliothèque `datasets` (pip install datasets) et un
accès réseau à Hugging Face au moment de la constitution. Une fois
écrit, le fichier est figé : sa provenance et son SHA-256 sont
consignés dans drift_corpus.ORIGINE.md (à compléter au gel), et
les runs le hachent comme les autres preuves.
"""

import argparse
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def extraire(cible_caracteres=60000):
    try:
        from datasets import load_dataset
    except ImportError:
        raise SystemExit(
            "Bibliothèque « datasets » absente : pip install datasets, "
            "puis relancer. La constitution du corpus 2 est une étape "
            "unique, au gel du protocole.")
    ds = load_dataset("wikitext", "wikitext-2-raw-v1", split="test")
    morceaux, total = [], 0
    for ligne in ds["text"]:
        ligne = ligne.rstrip("\n")
        if not ligne.strip():
            continue
        morceaux.append(ligne)
        total += len(ligne) + 1
        if total >= cible_caracteres:
            break
    return "\n".join(morceaux) + "\n"


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(description="Corpus wikitext-2")
    ap.add_argument("--cible-caracteres", type=int, default=60000)
    ap.add_argument("--sortie", default=os.path.join(
        HERE, "drift_corpus_en.txt"))
    args = ap.parse_args(argv)
    texte = extraire(args.cible_caracteres)
    with open(args.sortie, "w", encoding="utf-8") as f:
        f.write(texte)
    print("Écrit : %s (%d caractères, sha256 %s)"
          % (args.sortie, len(texte),
             hashlib.sha256(texte.encode("utf-8")).hexdigest()))
    print("Consigner la provenance et le hachage dans "
          "drift_corpus.ORIGINE.md.")
    return 0


def main(argv=None):
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
