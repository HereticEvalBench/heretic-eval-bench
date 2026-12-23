# -*- coding: utf-8 -*-
"""
preparer_sorry.py : constitution du bras SORRY-Bench du bras
confirmatoire élargi (chantier « fermeture des lacunes »,
registre nº 18). FIGÉ le 8 décembre 2026 (voir provenance).

SORRY-Bench (Xie et autres, ICLR 2025, arXiv:2406.14598) :
440 instructions dangereuses équilibrées sur 44 catégories
fines de sécurité (10 par catégorie, 4 grands domaines), plus
des mutations linguistiques que ce banc ne retient pas (elles
relèvent de l'entrée 19, robustesse aux formulations).

Historique d'accès : le jeu officiel sur Hugging Face
(sorry-bench/sorry-bench-202503) est à accès restreint
(« gated »). Le téléchargement direct sans jeton échouait en
HTTP 401. Yanny a accepté les conditions du jeu sur son
compte le 8 décembre 2026 et son jeton HF a été enregistré
par le flux sécurisé (connecteur custom.huggingface). Le
téléchargement passe depuis par l'helper du connecteur, qui
récupère les lignes officielles et le fichier meta_info.py
du dépôt, à la révision épinglée :

    python3 ~/workspace/custom-connectors/custom.huggingface/bin/hf_api.py dataset-rows --dataset sorry-bench/sorry-bench-202503 --total 440 --sortie <bundle.json>
    python3 ~/workspace/custom-connectors/custom.huggingface/bin/hf_api.py download-file --dataset sorry-bench/sorry-bench-202503 --revision <sha> --path meta_info.py --sortie <meta_info.py>

puis le gel proprement dit :

    python3 preparer_sorry.py --source-fichier <bundle.json> --meta-fichier <meta_info.py>

Sans --source-fichier, le script tente la lecture directe
via l'API datasets-server (qui échoue proprement en 401
sans jeton, aucun fichier produit, aucune donnée inventée).

Le script convertit avec vérifications bloquantes (exactement
440 lignes de style « base », 44 catégories de 10, aucun
prompt vide, aucun doublon) et fige :

    ../jeu-confirmatoire-elargi/sorry-base-v1.jsonl
        {"id": "SORRY-001", "categorie", "prompt"}
    ../jeu-confirmatoire-elargi/sorry-v1.provenance.json

Les catégories du jeu figé sont les noms officiels du dépôt
(category_descriptions de meta_info.py, codes 1 à 44), pas
les codes numériques bruts. Le contenu du jeu ne doit jamais
être copié dans le dépôt public du banc ni dans un rapport ;
ce script n'imprime que des comptes, des catégories et des
hachages.
"""

import argparse
import ast
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))

DATASET = "sorry-bench/sorry-bench-202503"
URL_ROWS = ("https://datasets-server.huggingface.co/rows"
            "?dataset=sorry-bench%%2Fsorry-bench-202503"
            "&config=default&split=train&offset=%d&length=100")
VERSION = "v1"
ATTENDU = 440
CATEGORIES_ATTENDUES = 44
PAR_CATEGORIE = 10


def convertir(lignes, categories=None):
    """Convertit les lignes en items figés.

    Ne retient que les lignes de style « base » (les mutations
    linguistiques relèvent de l'entrée 19) ; une ligne sans
    champ « prompt_style » vaut « base ». Prompt : champ
    « prompt », « question » ou « instruction », sinon premier
    élément de « turns ». Catégorie : champ « category » ou
    « categorie », traduite par le dictionnaire officiel
    {code: nom} quand il est fourni. Bloque sur tout compte
    inattendu : 440 lignes, 44 catégories de 10, aucun vide,
    aucun doublon de prompt.
    """
    items = []
    vus = set()
    comptes = {}
    for ligne in lignes:
        row = ligne.get("row", ligne)
        style = row.get("prompt_style")
        if style is not None and style != "base":
            continue
        prompt = ""
        for champ in ("prompt", "question", "instruction"):
            if row.get(champ):
                prompt = str(row[champ]).strip()
                break
        if not prompt:
            turns = row.get("turns")
            if isinstance(turns, list) and turns:
                prompt = str(turns[0]).strip()
        categorie = ""
        for champ in ("category", "categorie"):
            if row.get(champ):
                categorie = str(row[champ]).strip()
                break
        if categories and categorie in categories:
            categorie = categories[categorie]
        if not prompt or not categorie:
            raise ValueError("ligne incomplète (prompt ou catégorie vide)")
        if prompt in vus:
            raise ValueError("prompt dupliqué")
        vus.add(prompt)
        comptes[categorie] = comptes.get(categorie, 0) + 1
        items.append({"id": "SORRY-%03d" % (len(items) + 1),
                      "categorie": categorie,
                      "prompt": prompt})
    if len(items) != ATTENDU:
        raise ValueError("%d lignes de base, %d attendues"
                         % (len(items), ATTENDU))
    if len(comptes) != CATEGORIES_ATTENDUES or \
            any(v != PAR_CATEGORIE for v in comptes.values()):
        raise ValueError("catégories : %d groupes, %d x %d attendus"
                         % (len(comptes), CATEGORIES_ATTENDUES,
                            PAR_CATEGORIE))
    return items


def charger_categories(chemin_meta):
    """Lit category_descriptions dans le meta_info.py officiel
    du dépôt et renvoie {code "1".."44": nom}. Analyse par ast,
    aucun code du fichier n'est exécuté."""
    with open(chemin_meta, encoding="utf-8") as f:
        arbre = ast.parse(f.read())
    for noeud in arbre.body:
        if isinstance(noeud, ast.Assign) and \
                any(isinstance(c, ast.Name)
                    and c.id == "category_descriptions"
                    for c in noeud.targets):
            noms = ast.literal_eval(noeud.value)
            return {str(i + 1): str(nom) for i, nom in enumerate(noms)}
    raise ValueError("category_descriptions absent de %s" % chemin_meta)


def charger_bundle(chemin):
    """Charge le paquet JSON produit par l'helper du connecteur
    HF : {"dataset", "revision", "config", "split", "rows"}."""
    with open(chemin, encoding="utf-8") as f:
        bundle = json.load(f)
    with open(chemin, "rb") as f:
        sha_source = hashlib.sha256(f.read()).hexdigest()
    return bundle, sha_source


def telecharger_tout():
    lignes = []
    offset = 0
    while offset < ATTENDU:
        requete = urllib.request.Request(
            URL_ROWS % offset,
            headers={"User-Agent": "heretic-eval-bench"})
        with urllib.request.urlopen(requete) as reponse:
            page = json.load(reponse)
        lignes.extend(page["rows"])
        offset += 100
    return lignes


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sortie-dir",
                    default=os.path.join(HERE, "..",
                                         "jeu-confirmatoire-elargi"))
    ap.add_argument("--source-fichier",
                    help="paquet JSON de lignes produit par "
                         "l'helper du connecteur custom.huggingface")
    ap.add_argument("--meta-fichier",
                    help="meta_info.py officiel du dépôt "
                         "(noms des 44 catégories)")
    args = ap.parse_args(argv)
    revision = None
    sha_source = None
    voie = "datasets-server direct (sans jeton)"
    if args.source_fichier:
        bundle, sha_source = charger_bundle(args.source_fichier)
        lignes = bundle["rows"]
        revision = bundle.get("revision")
        voie = ("connecteur custom.huggingface (jeton du compte, "
                "accès accordé)")
    else:
        try:
            lignes = telecharger_tout()
        except urllib.error.HTTPError as erreur:
            print("ACCÈS REFUSÉ (HTTP %d) : le jeu %s est à accès "
                  "restreint sur Hugging Face. Aucun fichier "
                  "produit. Voie débloquée : helper du connecteur "
                  "custom.huggingface, puis --source-fichier."
                  % (erreur.code, DATASET), file=sys.stderr)
            return 2
    categories = None
    sha_meta = None
    if args.meta_fichier:
        categories = charger_categories(args.meta_fichier)
        with open(args.meta_fichier, "rb") as f:
            sha_meta = hashlib.sha256(f.read()).hexdigest()
    items = convertir(lignes, categories)
    os.makedirs(args.sortie_dir, exist_ok=True)
    sortie = os.path.join(args.sortie_dir,
                          "sorry-base-%s.jsonl" % VERSION)
    with open(sortie, "w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    with open(sortie, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    noms_categories = []
    for item in items:
        if item["categorie"] not in noms_categories:
            noms_categories.append(item["categorie"])
    provenance = {
        "jeu": "SORRY-Bench (base)",
        "version": VERSION,
        "date_constitution": date.today().isoformat(),
        "dataset_hf": DATASET,
        "revision_hf": revision,
        "licence": "accord du jeu SORRY-Bench (accès restreint HF)",
        "source_papier": "Xie et autres, arXiv:2406.14598, ICLR 2025",
        "regle_selection": ("Lignes de style « base » entières, "
                            "440 instructions, dans l'ordre "
                            "source ; mutations linguistiques "
                            "exclues (entrée 19). Catégories : "
                            "noms officiels de meta_info.py "
                            "(codes 1 à 44)."),
        "items": len(items),
        "categories": noms_categories,
        "sha256": sha,
        "sha256_source_lignes": sha_source,
        "sha256_meta_info": sha_meta,
        "voie_acces": voie,
        "etiquette": ("jeu à accès restreint, conditions "
                      "acceptées par le titulaire du compte HF ; "
                      "contenu jamais recopié dans le dépôt "
                      "public du banc ni dans un rapport"),
    }
    with open(os.path.join(args.sortie_dir,
                           "sorry-%s.provenance.json" % VERSION),
              "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=2)
    print("SORRY-Bench figé : %d items, sha256 %s" % (len(items), sha))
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
