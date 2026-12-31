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
  4. docs/landscape.html, synthese (section « ce que le paysage
     montre ») : les comptes tires des criteres du tableau sont
     recalcules sur les cellules du premier tableau, trois langues :
     lignes appariees contre la base (colonne « apparie », cellule
     commencant par le oui de la langue), lignes ou la relecture
     humaine est nommee (colonne « relecture humaine », meme
     regle), lignes qui executent leurs propres tests et ne vendent
     aucun acces (colonne « vend l'acces » valant le non sec ou le
     non suivi d'une virgule, et colonne « invites » ne commencant
     pas par le marqueur de republication de la langue). Les
     comptes historiques du recit (les treize d'origine) ne sont
     pas derives du tableau actuel et ne sont jamais touches.
     Controle zero : si une cellule des colonnes « protocole gele »
     ou « DOI » commencait par le oui de la langue, la phrase du
     recit (« aucun », « none », « aucun protocole gele ni DOI »)
     deviendrait fausse ; le generateur le signale alors en alerte
     et sort en erreur au lieu de reecrire un texte qu'il ne peut
     pas formuler.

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
    return traiter_landscape_synthese(texte, langue)


# --- Synthese Landscape : comptes derives des criteres du tableau ---------

ALERTES = []

_MOTS_ZH_PETITS = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六",
                   7: "七", 8: "八", 9: "九"}


def _mot_zh_petit(n):
    return _MOTS_ZH_PETITS[n] if n < 10 else cc.mot_zh(n)


def _cellules_premier_tableau(texte):
    """Cellules nettoyees du premier tableau, une liste par ligne."""
    m = re.search(r'<table.*?</table>', texte, re.S)
    if not m:
        return []
    lignes = []
    for tr in re.findall(r'<tr>(.*?)</tr>', m.group(0), re.S)[1:]:
        cellules = []
        for td in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S):
            propre = re.sub(r'<[^>]+>', ' ', td)
            propre = re.sub(r'\s+', ' ', propre).strip()
            cellules.append(propre)
        if len(cellules) >= 10:
            lignes.append(cellules)
    return lignes


def _comptes_synthese(cellules, langue):
    """Comptes de synthese lus sur les cellules, par langue de page."""
    if langue == "en":
        oui, non_sec, repub = "Yes", "No", "None of its own"
    elif langue == "fr":
        oui, non_sec, repub = "Oui", "Non", ("Aucune des siennes",
                                             "Aucun des siens")
    else:
        oui, non_sec, repub = "是", "否", "没有自己的"

    def ne_vend_pas(cellule):
        if cellule == non_sec:
            return True
        return cellule.startswith(non_sec + ",") or \
            cellule.startswith(non_sec + "，")

    apparies = sum(1 for c in cellules if c[6].startswith(oui))
    humains = sum(1 for c in cellules if c[9].startswith(oui))
    propres = sum(1 for c in cellules
                  if ne_vend_pas(c[5]) and not c[2].startswith(repub))
    gele_doi = sum(1 for c in cellules
                   if c[7].startswith(oui) or c[8].startswith(oui))
    return apparies, humains, propres, gele_doi


def traiter_landscape_synthese(texte, langue):
    """Recit de synthese Landscape : comptes recalcules sur le tableau."""
    cellules = _cellules_premier_tableau(texte)
    if not cellules:
        return texte
    apparies, humains, propres, gele_doi = _comptes_synthese(cellules, langue)
    if gele_doi:
        ALERTES.append(
            "landscape (%s) : %d cellule(s) protocole gele / DOI "
            "commencent par le oui de la langue ; la phrase « aucun » "
            "du recit n'est plus derivable, a reformuler a la main."
            % (langue, gele_doi))
    if langue == "en":
        mots = "|".join(re.escape(cc.mot_en(k)) for k in range(1, 41))
        mots_cap = "|".join(re.escape(cc.mot_en(k, capitale=True))
                            for k in range(1, 41))
        texte = re.sub(r'\b(?:%s)\b(?= of the (?:%s) run their own tests '
                       r'and sell no model access)' % (mots_cap, mots),
                       cc.mot_en(propres, capitale=True), texte)
        texte = re.sub(r'(?<=only )(?:%s)(?= measure an edited build '
                       r'against its own base)' % mots,
                       cc.mot_en(apparies), texte)
        texte = re.sub(r'(?<=human review is named in )(?:%s)'
                       r'(?= places)' % mots,
                       cc.mot_en(humains), texte)
    elif langue == "fr":
        mots = "|".join(re.escape(cc.mot_fr(k)) for k in range(1, 41))
        mots_cap = "|".join(re.escape(cc.mot_fr(k).capitalize())
                            for k in range(1, 41))
        texte = re.sub(r'(?:%s)(?= des (?:%s) exécutent leurs propres '
                       r'tests et ne vendent aucun accès)'
                       % (mots_cap, mots),
                       cc.mot_fr(propres).capitalize(), texte)
        texte = re.sub(r'(?:%s)(?= seulement mesurent un build édité '
                       r'contre sa propre base)' % mots,
                       cc.mot_fr(apparies), texte)
        texte = re.sub(r'(?<=la relecture humaine est nommée à )(?:%s)'
                       r'(?= endroits)' % mots,
                       cc.mot_fr(humains), texte)
    else:
        mots = "|".join(re.escape(_mot_zh_petit(k)) for k in range(1, 41))
        texte = re.sub(r'(?:%s)(?=个运行自己的测试且不出售模型访问)' % mots,
                       _mot_zh_petit(propres), texte)
        texte = re.sub(r'(?:%s)(?=个把一个编辑后的构建对照其自己的基础测量)'
                       % mots, _mot_zh_petit(apparies), texte)
        texte = re.sub(r'(?<=人工评审在)(?:%s)(?=处被指名)' % mots,
                       _mot_zh_petit(humains), texte)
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
    for alerte in ALERTES:
        print("ALERTE : " + alerte)
    if args.verifier:
        print("Verification terminee : %d fichier(s) en ecart." % ecarts)
        return 1 if (ecarts or ALERTES) else 0
    print("Generation terminee : %d fichier(s) reecrit(s)." % total)
    return 1 if ALERTES else 0


if __name__ == "__main__":
    sys.exit(main())
