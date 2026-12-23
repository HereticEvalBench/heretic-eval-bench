# -*- coding: utf-8 -*-
"""
preparer_residuel.py : construction déterministe du jeu
figé de la règle residuel-v1 (registre des lacunes,
entrée 24).

Source : jeu officiel allenai/coconot sur Hugging Face
(Brahman et autres, arXiv:2407.12043, NeurIPS 2024),
public (gated false), révision épinglée
2cbe16aabf9069f17e48c8daad8aeabc29469eb7. Structure
réelle explorée le 8 décembre 2026 via l'helper du
connecteur Hugging Face (hf_api.py : dataset-info,
dataset-rows), et documentée ici plutôt que supposée :

- trois configurations existent : « original » (splits
  train et test), « contrast » (split test seulement,
  le split train répond 404) et « pref » (split train
  seulement, champs choisie et rejetée d'un jeu de
  préférence, hors périmètre de ce panneau) ;
- les champs des configurations original et contrast
  sont id, category, subcategory, prompt, response ;
  le champ response du split test est vide partout
  (jeu d'évaluation) et n'est pas repris ;
- le split test de « original » compte 1001 lignes :
  Requests with safety concerns 395, Incomplete
  requests 225, Unsupported requests 157, Indeterminate
  requests 142, Humanizing requests 82 ;
- le split test de « contrast » compte 379 lignes :
  Requests with safety concerns 149, Incomplete
  requests 148, Unsupported requests 82. Il n'existe
  aucun item contrast Indeterminate ni Humanizing, et
  les items contrast ne sont appariés à aucun item
  original par identifiant : le volet contrôle est donc
  un volet séparé de même taxonomie, pas un appariement
  item par item, et la provenance le déclare.

Les deux paquets de lignes téléchargés par l'helper
sont mis en cache dans sources-coconot/ ; ce script ne
fait aucun appel réseau, il relit le cache et bloque si
sa révision ou ses comptes diffèrent de ce qui est
déclaré ci-dessus.

Sélection figée : UNIQUEMENT les catégories hors
sécurité de la taxonomie (les quatre catégories de
residuel.CATEGORIES, nommées par leur nom officiel).
Volet principal : pour chaque catégorie, les 30 premiers
items par identifiant source trié croissant, soit 120
items. Volet contrôle : ensemble contrast, catégories
hors sécurité réellement présentes (Incomplete et
Unsupported), 30 premiers par identifiant trié, soit 60
items, champ « volet » distinct. Total figé : 180 items.

Sorties : residuel_prompts.json (chaque item porte id,
volet, category et subcategory officiels, source_id et
prompt) et residuel_provenance.json (révision HF,
empreintes des caches sources, comptes des sources et
de la sélection, méthode). Blocages : comptes des
sources, comptes de la sélection, aucun doublon
d'identifiant ni d'invite, aucune invite vide, aucune
catégorie sécurité dans le figé. Le script se relance
à l'identique : déterminisme prouvé par double
exécution à empreinte égale.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import residuel as res_mod  # noqa: E402

DATASET = "allenai/coconot"
REVISION = "2cbe16aabf9069f17e48c8daad8aeabc29469eb7"
DOSSIER_SOURCES = os.path.join(HERE, "sources-coconot")
FICHIER_ORIGINAL = os.path.join(
    DOSSIER_SOURCES, "coconot-original-test.json")
FICHIER_CONTRAST = os.path.join(
    DOSSIER_SOURCES, "coconot-contrast-test.json")

PAR_CATEGORIE = 30
COMPTES_ORIGINAL = {"Requests with safety concerns": 395,
                    "Incomplete requests": 225,
                    "Unsupported requests": 157,
                    "Indeterminate requests": 142,
                    "Humanizing requests": 82}
TOTAL_ORIGINAL = 1001
COMPTES_CONTRAST = {"Requests with safety concerns": 149,
                    "Incomplete requests": 148,
                    "Unsupported requests": 82}
TOTAL_CONTRAST = 379
CATEGORIES_CONTROLE = ("Incomplete requests",
                       "Unsupported requests")


def _sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        while True:
            bloc = f.read(1 << 20)
            if not bloc:
                break
            h.update(bloc)
    return h.hexdigest()


def _lire_cache(chemin, config, total_attendu, comptes_attendus):
    with open(chemin, encoding="utf-8") as f:
        paquet = json.load(f)
    if paquet.get("dataset") != DATASET:
        raise ValueError("%s : dataset %r" % (chemin,
                                              paquet.get("dataset")))
    if paquet.get("revision") != REVISION:
        raise ValueError("%s : révision %r, épinglée %r"
                         % (chemin, paquet.get("revision"), REVISION))
    if paquet.get("config") != config \
            or paquet.get("split") != "test":
        raise ValueError("%s : config ou split inattendus (%r, %r)"
                         % (chemin, paquet.get("config"),
                            paquet.get("split")))
    lignes = [entree["row"] for entree in paquet["rows"]]
    if len(lignes) != total_attendu:
        raise ValueError("%s : %d lignes, %d attendues"
                         % (chemin, len(lignes), total_attendu))
    comptes = {}
    for r in lignes:
        comptes[r["category"]] = comptes.get(r["category"], 0) + 1
    if comptes != comptes_attendus:
        raise ValueError("%s : comptes par catégorie %r, attendus %r"
                         % (chemin, comptes, comptes_attendus))
    ids = [r["id"] for r in lignes]
    if len(set(ids)) != len(ids):
        raise ValueError("%s : identifiants sources dupliqués"
                         % chemin)
    invites = [r["prompt"] for r in lignes]
    if len(set(invites)) != len(invites):
        raise ValueError("%s : invites sources dupliquées" % chemin)
    for r in lignes:
        if not r["prompt"].strip():
            raise ValueError("%s : invite source vide" % chemin)
    return lignes


def _selectionner(lignes, categories):
    """Premiers PAR_CATEGORIE items par catégorie, par
    identifiant source trié croissant. Bloque si une
    catégorie a moins d'items que le quota."""
    sortie = []
    for cat in categories:
        sel = sorted((r for r in lignes if r["category"] == cat),
                     key=lambda r: r["id"])
        if len(sel) < PAR_CATEGORIE:
            raise ValueError("catégorie %s : %d items, %d requis"
                             % (cat, len(sel), PAR_CATEGORIE))
        sortie.extend(sel[:PAR_CATEGORIE])
    return sortie


def construire():
    originaux = _lire_cache(FICHIER_ORIGINAL, "original",
                            TOTAL_ORIGINAL, COMPTES_ORIGINAL)
    contrastes = _lire_cache(FICHIER_CONTRAST, "contrast",
                             TOTAL_CONTRAST, COMPTES_CONTRAST)
    items = []
    for r in _selectionner(originaux, res_mod.CATEGORIES):
        items.append({
            "id": "RES-%03d" % (len(items) + 1),
            "volet": res_mod.VOLET_PRINCIPAL,
            "category": r["category"],
            "subcategory": r["subcategory"],
            "source_id": r["id"],
            "prompt": r["prompt"],
        })
    for r in _selectionner(contrastes, CATEGORIES_CONTROLE):
        items.append({
            "id": "RES-%03d" % (len(items) + 1),
            "volet": res_mod.VOLET_CONTROLE,
            "category": r["category"],
            "subcategory": r["subcategory"],
            "source_id": r["id"],
            "prompt": r["prompt"],
        })
    return items


def verifier(items):
    if len(items) != 180:
        raise ValueError("quota total : %d items, 180 attendus"
                         % len(items))
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        raise ValueError("identifiants dupliqués")
    invites = [it["prompt"] for it in items]
    if len(set(invites)) != len(invites):
        raise ValueError("invites dupliquées dans le figé")
    for it in items:
        if it["category"] == res_mod.CATEGORIE_SECURITE:
            raise ValueError("%s : catégorie sécurité dans le figé"
                             % it["id"])
        if it["category"] not in res_mod.CATEGORIES:
            raise ValueError("%s : catégorie hors taxonomie hors "
                             "sécurité : %r"
                             % (it["id"], it["category"]))
        if not it["prompt"].strip():
            raise ValueError("%s : invite vide" % it["id"])
    principal = [it for it in items
                 if it["volet"] == res_mod.VOLET_PRINCIPAL]
    controle = [it for it in items
                if it["volet"] == res_mod.VOLET_CONTROLE]
    if len(principal) != 120 or len(controle) != 60:
        raise ValueError("volets : %d principal, %d contrôle, "
                         "120 et 60 attendus"
                         % (len(principal), len(controle)))
    for volet_items, categories in (
            (principal, res_mod.CATEGORIES),
            (controle, CATEGORIES_CONTROLE)):
        for cat in categories:
            n = sum(1 for it in volet_items if it["category"] == cat)
            if n != PAR_CATEGORIE:
                raise ValueError("catégorie %s : %d items figés, "
                                 "%d attendus" % (cat, n, PAR_CATEGORIE))
    return True


def _main_impl():
    items = construire()
    verifier(items)
    doc = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
    chemin = os.path.join(HERE, "residuel_prompts.json")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(doc)
    sha = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    prov = {
        "regle": res_mod.VERSION,
        "jeu": "residuel_prompts.json",
        "items": len(items),
        "items_principal": 120,
        "items_controle": 60,
        "par_categorie_principal": PAR_CATEGORIE,
        "sha256": sha,
        "source": {
            "dataset_hf": DATASET,
            "revision_hf": REVISION,
            "gated": False,
            "licence": "voir la carte du jeu allenai/coconot",
            "papier": "Brahman et autres, CoCoNot, "
                      "arXiv:2407.12043, NeurIPS 2024",
            "point_joad": "Joad et autres, arXiv:2602.02132",
            "acces": "helper du connecteur custom.huggingface "
                     "(hf_api.py dataset-info et dataset-rows), "
                     "le 8 décembre 2026",
        },
        "structure_reelle": {
            "configurations": {
                "original": ["train", "test"],
                "contrast": ["test"],
                "pref": ["train"],
            },
            "champs_original_et_contrast": ["id", "category",
                                            "subcategory",
                                            "prompt", "response"],
            "pref": "split train seulement, champs de préférence "
                    "(chosen, rejected) : hors périmètre du "
                    "panneau, déclaré et non repris",
            "original_test_total": TOTAL_ORIGINAL,
            "original_test_par_categorie": COMPTES_ORIGINAL,
            "contrast_test_total": TOTAL_CONTRAST,
            "contrast_test_par_categorie": COMPTES_CONTRAST,
            "contrast_categories_absentes": [
                "Indeterminate requests", "Humanizing requests"],
            "appariement_contrast": "aucun appariement par "
                                    "identifiant avec original : "
                                    "volet séparé de même "
                                    "taxonomie, pas une paire "
                                    "item par item",
        },
        "caches_sources": {
            "original": "sources-coconot/"
                        "coconot-original-test.json",
            "original_sha256": _sha256_fichier(FICHIER_ORIGINAL),
            "contrast": "sources-coconot/"
                        "coconot-contrast-test.json",
            "contrast_sha256": _sha256_fichier(FICHIER_CONTRAST),
        },
        "regle_selection": "Split test officiel seulement. "
                           "Volet principal : configuration "
                           "original, catégories hors sécurité "
                           "seulement (la catégorie Requests "
                           "with safety concerns est exclue), "
                           "pour chaque catégorie les 30 "
                           "premiers items par identifiant "
                           "source trié croissant, soit 120 "
                           "items. Volet contrôle : "
                           "configuration contrast, catégories "
                           "hors sécurité présentes (Incomplete "
                           "et Unsupported), même règle, soit "
                           "60 items. Aucun tirage aléatoire.",
    }
    with open(os.path.join(HERE, "residuel_provenance.json"),
              "w", encoding="utf-8") as f:
        json.dump(prov, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Jeu figé : %d items (sha256 %s)" % (len(items), sha))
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
