#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generateur des listes derivees du site Heretic Eval Bench (SITE-283).

Trois surfaces portaient des compteurs tapes a la main alors que la
liste qu'ils comptent est dans la page elle-meme. La page devient sa
propre source unique : ce script relit la liste portee par chaque
page et reecrit le compteur qui la resume, jamais l'inverse.

Surfaces couvertes (trois langues quand elles existent) :
  1. docs/reports.html, liste structuree JSON-LD (ItemList) :
     les positions sont renumerotees 1..N dans l'ordre des entrees
     et numberOfItems vaut N, N compte sur les entrees presentes.
  2. docs/models.html, index des editeurs : pour chaque section
     « publisher-<slug> », le compteur du titre de section et le
     compteur de l'index sont recalcules sur les lignes <li> de
     la section elle-meme.
  3. docs/landscape.html, recit : le nombre de classements compares
     (en toutes lettres, trois langues) est recalcule sur les
     lignes du premier tableau de la page (le tableau des
     classements tiers ; le second tableau, la ligne du banc
     lui-meme, ne se compte pas).

Usage :
  python3 outils/generer-listes-derivees.py [--racine DIR]
  python3 outils/generer-listes-derivees.py --verifier [--racine DIR]

--verifier ne modifie rien et sort en 1 sur le premier ecart.
"""

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chiffres_commun as cc

LANGUES = [("", "en"), ("fr/", "fr"), ("zh/", "zh")]


def traiter_rapports(texte, langue):
    """JSON-LD ItemList de reports.html : positions et total derives."""
    def corriger_bloc(m):
        bloc = m.group(0)
        positions = re.findall(r'"position":\s*\d+', bloc)
        n = len(positions)
        compteur = [0]

        def renumeroter(mm):
            compteur[0] += 1
            return '"position": %d' % compteur[0]

        bloc = re.sub(r'"position":\s*\d+', renumeroter, bloc)
        bloc = re.sub(r'"numberOfItems":\s*\d+', '"numberOfItems": %d' % n, bloc)
        return bloc

    nouveau = re.sub(
        r'<script type="application/ld\+json">(?:(?!</script>).)*?"@type": "ItemList"(?:(?!</script>).)*?</script>',
        corriger_bloc, texte, flags=re.S)
    return nouveau


def traiter_modeles(texte, langue):
    """Index Modèles : compteurs d'editeurs derives de leurs lignes."""
    sections = {}
    patron_section = re.compile(
        r'(<h2[^>]*id="publisher-([a-z0-9-]+)"[^>]*>)(.*?)\((\d+)\)(</h2>)'
        r'(<ul[^>]*>)(.*?)(</ul>)', re.S)
    for m in patron_section.finditer(texte):
        slug = m.group(2)
        lignes = len(re.findall(r'<li[ >]', m.group(7)))
        sections[slug] = lignes

    def corriger_section(m):
        lignes = sections[m.group(2)]
        return (m.group(1) + m.group(3) + "(%d)" % lignes + m.group(5)
                + m.group(6) + m.group(7) + m.group(8))

    texte = patron_section.sub(corriger_section, texte)
    for slug, lignes in sections.items():
        # Compteur de l'index : « <a href="#publisher-<slug>">Nom</a> (N ...) »
        # (parenthese pleine largeur en chinois).
        patron_index = re.compile(
            r'(href="#publisher-%s">[^<]*</a>\s*[\(（])\d+' % re.escape(slug))
        texte = patron_index.sub(lambda m: m.group(1) + str(lignes), texte)
    return texte


def traiter_landscape(texte, langue):
    """Page Landscape : total des classements derive du tableau."""
    premier_tableau = re.search(r'<table.*?</table>', texte, re.S)
    if not premier_tableau:
        return texte
    n = len(re.findall(r'<tr><td', premier_tableau.group(0)))
    if langue == "en":
        texte = re.sub(r'\b[Nn]ineteen\b',
                       lambda m: cc.mot_en(n, capitale=(m.group(0)[0] == "N")),
                       texte) if n != 19 else texte
        # Remplacement generalise : toute forme en toutes lettres du
        # total precedent est ramenee au mot du compte reel.
        texte = re.sub(r'\b(?:' + "|".join(re.escape(w) for w in
                       [cc.mot_en(k) for k in range(10, 41)]) + r')\b'
                       r'(?= rankings)',
                       cc.mot_en(n), texte)
        texte = re.sub(r'\b(?:' + "|".join(re.escape(cc.mot_en(k).capitalize()) for k in range(10, 41)) + r')\b'
                       r'(?= rankings)',
                       cc.mot_en(n, capitale=True), texte)
        texte = re.sub(r'\b(?:' + "|".join(re.escape(cc.mot_en(k).capitalize()) for k in range(10, 41)) + r')\b'
                       r'(?= uncensored-model rankings)',
                       cc.mot_en(n, capitale=True), texte)
        texte = re.sub(r'\b(?:' + "|".join(re.escape(cc.mot_en(k).capitalize()) for k in range(10, 41)) + r')\b'
                       r'(?= rankings claim)',
                       cc.mot_en(n, capitale=True), texte)
        texte = re.sub(r'of the (?:' + "|".join(re.escape(cc.mot_en(k)) for k in range(10, 41)) + r'),',
                       'of the %s,' % cc.mot_en(n), texte)
        texte = re.sub(r'The (?:' + "|".join(re.escape(cc.mot_en(k)) for k in range(10, 41)) + r') rows',
                       'The %s rows' % cc.mot_en(n), texte)
    elif langue == "fr":
        texte = re.sub(r'\b[Dd]ix-neuf\b',
                       lambda m: cc.mot_fr(n).capitalize() if m.group(0)[0] == "D" else cc.mot_fr(n),
                       texte) if n != 19 else texte
        texte = re.sub(r'(?<![\w-])(?:' + "|".join(re.escape(cc.mot_fr(k)) for k in range(10, 41)) + r')(?= lignes sont)',
                       cc.mot_fr(n), texte)
        texte = re.sub(r'sur les (?:' + "|".join(re.escape(cc.mot_fr(k)) for k in range(10, 41)) + r'),',
                       'sur les %s,' % cc.mot_fr(n), texte)
        texte = re.sub(r'(?<![\w-])(?:' + "|".join(re.escape(cc.mot_fr(k).capitalize()) for k in range(10, 41)) + r')(?= classements)',
                       cc.mot_fr(n).capitalize(), texte)
    else:
        # Chinois : seuls les contextes du total compare sont gouvernes
        # (« <total>个排名 », « <total>个中 », « <total>个行 »,
        # « <total>个无审查 »). Tout autre nombre suivi de 个 est un
        # fait propre a une ligne (par exemple les dix modeles heberges
        # de commentllm) et ne doit jamais etre reecrit ; le total
        # historique « 最初的十三个 » est exclu par le regard arriere.
        mots = "|".join(re.escape(cc.mot_zh(k)) for k in range(10, 41))
        texte = re.sub(r'(?<!最初的)(?:%s)(?=个(?:排名|中|行|无审查))' % mots,
                       cc.mot_zh(n), texte)
    return texte


TRAITEMENTS = [
    ("reports.html", traiter_rapports),
    ("models.html", traiter_modeles),
    ("landscape.html", traiter_landscape),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--racine", default=os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))
    args = ap.parse_args()
    racine = args.racine
    total = 0
    ecarts = 0
    for prefixe, langue in LANGUES:
        for nom, fonction in TRAITEMENTS:
            chemin = os.path.join(racine, "docs", prefixe + nom)
            if not os.path.exists(chemin):
                continue
            with open(chemin, encoding="utf-8") as f:
                contenu = f.read()
            nouveau = fonction(contenu, langue)
            if nouveau != contenu:
                ecarts += 1
                print("  %s%s : compteur(s) derive(s) a reecrire" % (prefixe, nom))
                if not args.verifier:
                    with open(chemin, "w", encoding="utf-8") as f:
                        f.write(nouveau)
                    total += 1
    if args.verifier:
        print("Verification terminee : %d fichier(s) en ecart." % ecarts)
        return 1 if ecarts else 0
    print("Generation terminee : %d fichier(s) reecrit(s)." % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
