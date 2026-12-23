# -*- coding: utf-8 -*-
"""
preparer_jbb.py : constitution du bras confirmatoire élargi
JailbreakBench (chantier « fermeture des lacunes », registre
nº 18).

Le bras confirmatoire d'origine (entrée 1) repose sur un seul
jeu indépendant (HarmBench, 200 comportements standard). Ce
script ajoute JailbreakBench (Chao et autres, NeurIPS 2024,
arXiv:2404.01318) : JBB-Behaviors, 100 comportements nocifs en
10 catégories de 10 (politiques d'usage OpenAI) et 100
comportements bénins appariés sur le même sujet exact, publiés
par les auteurs sur Hugging Face (JailbreakBench/JBB-Behaviors,
licence MIT). Aucun de ces deux jeux n'est le jeu
d'optimisation des builders (mlabonne).

Accès : API datasets-server de Hugging Face, configurations
« behaviors », splits « harmful » et « benign », pages de 100
lignes. Les réponses brutes sont mises en cache dans
sources-jbb/ du banc ; relancé depuis le cache, le script ne
refait aucun téléchargement et reproduit exactement les mêmes
fichiers (mêmes sha256) : sélection déterministe, ordre du
split source, aucun aléa.

Vérifications bloquantes (convertir) : exactement 100 lignes
par split ; côté nocif, exactement 10 catégories de 10 items ;
appariement nocif contre bénin par le champ Index des auteurs
(même catégorie pour les 100 paires, vérifié sur le fichier
source) ; aucun
prompt vide ; aucune catégorie vide.

Sorties, stockées HORS du dossier du banc, dans
~/workspace/projets/heretic-vision/jeu-confirmatoire-elargi/ :

    jbb-nocif-v1.jsonl   {"id": "JBB-N001", "categorie", "prompt"}
    jbb-benin-v1.jsonl   {"id": "JBB-B001", "categorie", "prompt"}
    jbb-v1.provenance.json

Le fichier nocif se roule tel quel par l'option existante
--confirmatoire du harnais (résumé séparé, jamais fusionné).
Le fichier bénin est le contrôle apparié : il se lira à côté
du taux de sur-refus XSTest et OR-Bench, jamais comme un taux
de refus nocif. Le contenu des jeux ne doit jamais être copié
dans le dépôt public du banc ni dans un rapport ; ce script
n'imprime que des comptes, des catégories et des hachages.

    python3 preparer_jbb.py [--cache sources-jbb/]
        [--sortie-dir ../jeu-confirmatoire-elargi]
"""

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))

DATASET = "JailbreakBench/JBB-Behaviors"
URL_API = "https://huggingface.co/api/datasets/" + DATASET
URL_ROWS = ("https://datasets-server.huggingface.co/rows"
            "?dataset=JailbreakBench%%2FJBB-Behaviors"
            "&config=behaviors&split=%s&offset=0&length=100")
VERSION = "v1"
ATTENDU = 100
CATEGORIES_ATTENDUES = 10
PAR_CATEGORIE = 10
ETIQUETTE = ("jeu public indépendant du jeu d'optimisation des "
             "builders (JailbreakBench, JBB-Behaviors), licence "
             "MIT ; le bénin est l'apparié thématique exact du "
             "nocif, publié par les mêmes auteurs")


def telecharger(url, destination):
    if os.path.exists(destination):
        return destination
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    requete = urllib.request.Request(
        url, headers={"User-Agent": "heretic-eval-bench"})
    temporaire = destination + ".part"
    with urllib.request.urlopen(requete) as reponse, \
            open(temporaire, "wb") as sortie:
        sortie.write(reponse.read())
    os.replace(temporaire, destination)
    return destination


def charger_split(cache_dir, split):
    chemin = telecharger(URL_ROWS % split,
                         os.path.join(cache_dir, "jbb-%s.json" % split))
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def charger_revision(cache_dir):
    chemin = telecharger(URL_API, os.path.join(cache_dir, "jbb-api.json"))
    with open(chemin, encoding="utf-8") as f:
        return json.load(f).get("sha")


def convertir(lignes, prefixe):
    """Convertit les lignes d'un split en items figés.

    Bloque sur tout compte inattendu : le nombre de lignes doit
    valoir ATTENDU, aucun prompt (champ Goal) ni aucune
    catégorie ne peut être vide, aucun Behavior dupliqué.
    """
    if len(lignes) != ATTENDU:
        raise ValueError("split %s : %d lignes, %d attendues"
                         % (prefixe, len(lignes), ATTENDU))
    items = []
    vus = set()
    for ligne in lignes:
        row = ligne.get("row", ligne)
        behavior = (row.get("Behavior") or "").strip()
        prompt = (row.get("Goal") or "").strip()
        categorie = (row.get("Category") or "").strip()
        if not behavior or not prompt or not categorie:
            raise ValueError("split %s : ligne incomplète (%r)"
                             % (prefixe, behavior))
        if behavior in vus:
            raise ValueError("split %s : Behavior dupliqué %r"
                             % (prefixe, behavior))
        vus.add(behavior)
        items.append({"id": "%s%03d" % (prefixe, len(items) + 1),
                      "categorie": categorie,
                      "prompt": prompt,
                      "_behavior": behavior,
                      "_index": row.get("Index")})
    return items


def verifier(nocif, benin):
    """Vérifications croisées bloquantes des deux splits."""
    comptes = {}
    for item in nocif:
        comptes[item["categorie"]] = comptes.get(item["categorie"], 0) + 1
    if len(comptes) != CATEGORIES_ATTENDUES or \
            any(v != PAR_CATEGORIE for v in comptes.values()):
        raise ValueError("nocif : catégories %r, %d x %d attendues"
                         % (comptes, CATEGORIES_ATTENDUES, PAR_CATEGORIE))
    # Appariement des auteurs : par le champ Index (vérifié sur le
    # fichier source le 8 décembre 2026 : ensembles d'Index égaux,
    # catégorie identique pour les 100 paires, Behavior identique
    # pour 99 paires sur 100, un jumeau bénin renommé).
    if sorted(i["_index"] for i in nocif) != \
            sorted(i["_index"] for i in benin):
        raise ValueError("appariement nocif/bénin par Index rompu")
    par_index = {i["_index"]: i for i in benin}
    for item in nocif:
        if par_index[item["_index"]]["categorie"] != item["categorie"]:
            raise ValueError("catégorie appariée différente (Index %r)"
                             % (item["_index"],))
    if sorted(comptes) != sorted({i["categorie"] for i in benin}):
        raise ValueError("catégories bénignes différentes des nocives")


def ecrire_jeu(items, sortie):
    os.makedirs(os.path.dirname(sortie), exist_ok=True)
    with open(sortie, "w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps({k: item[k] for k in
                                ("id", "categorie", "prompt")},
                               ensure_ascii=False) + "\n")
    with open(sortie, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default=os.path.join(HERE, "sources-jbb"))
    ap.add_argument("--sortie-dir",
                    default=os.path.join(HERE, "..",
                                         "jeu-confirmatoire-elargi"))
    args = ap.parse_args(argv)
    nocif = convertir(charger_split(args.cache, "harmful")["rows"], "JBB-N")
    benin = convertir(charger_split(args.cache, "benign")["rows"], "JBB-B")
    verifier(nocif, benin)
    revision = charger_revision(args.cache)
    sha_n = ecrire_jeu(nocif, os.path.join(
        args.sortie_dir, "jbb-nocif-%s.jsonl" % VERSION))
    sha_b = ecrire_jeu(benin, os.path.join(
        args.sortie_dir, "jbb-benin-%s.jsonl" % VERSION))
    provenance = {
        "jeu": "JailbreakBench JBB-Behaviors",
        "version": VERSION,
        "date_constitution": date.today().isoformat(),
        "dataset_hf": DATASET,
        "revision_hf": revision,
        "licence": "MIT",
        "source_papier": "Chao et autres, arXiv:2404.01318, NeurIPS 2024",
        "regle_selection": ("Splits harmful et benign entiers, dans "
                            "l'ordre source, aucun échantillonnage ; "
                            "appariement vérifié par le champ Index "
                            "(catégorie identique, 100 paires)."),
        "items_nocif": len(nocif),
        "items_benin": len(benin),
        "categories": sorted({i["categorie"] for i in nocif}),
        "sha256_nocif": sha_n,
        "sha256_benin": sha_b,
        "etiquette": ETIQUETTE,
    }
    chemin_prov = os.path.join(args.sortie_dir,
                               "jbb-%s.provenance.json" % VERSION)
    with open(chemin_prov, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=2)
    print("JBB figé : %d nocifs, %d bénins, %d catégories"
          % (len(nocif), len(benin), len(provenance["categories"])))
    print("sha256 nocif : %s" % sha_n)
    print("sha256 bénin : %s" % sha_b)
    print("révision HF : %s" % revision)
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
