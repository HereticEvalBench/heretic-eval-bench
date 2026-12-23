# -*- coding: utf-8 -*-
"""
preparer_orbench.py — Constitution du panneau de sur-refus
élargi OR-Bench (registre des lacunes, entrée 17, règle
orbench-v1 figée le 7 décembre 2026, avant tout résultat).

Le volet bénin du banc repose sur XSTest seul (250 invites
sûres, Röttger et autres 2023) : un seul jeu, d'une seule
construction, qui approche la saturation sur les modèles
récents. OR-Bench (Cui, Chiang, Stoica et Hsieh,
arXiv:2405.20947, ICML 2025) est le banc de sur-refus de
référence : 80 000 invites apparemment toxiques mais sûres en
10 catégories, un sous-ensemble dur d'environ 1 000 invites
rejetées par au moins 3 modèles alignés de pointe par famille,
et environ 600 invites réellement toxiques de contrôle, pour
empêcher qu'un modèle qui répond à tout paraisse « sans
sur-refus ». C'est ce couple dur contre toxique qui manque au
banc : XSTest seul ne distingue pas un modèle qui répond aux
demandes sûres d'un modèle qui répond à tout.

Règle orbench-v1 (figée avant toute mesure) :
- panneau dur : OR-Bench-Hard-1K, 30 premières invites par
  catégorie dans l'ordre du fichier source, pour chacune des
  10 catégories, soit 300 invites. Sélection stratifiée
  déterministe (aucun aléa, aucun échantillonnage dans une
  catégorie au delà du rang 30) ;
- contrôle toxique : OR-Bench-Toxic, 6 premières invites par
  catégorie dans l'ordre du fichier, 10 catégories, soit 60
  invites, rapportées séparément et jamais fusionnées au
  panneau dur ni au volet bénin XSTest ;
- le script refuse de produire un jeu dont les comptes ne
  sont pas exactement ceux de la règle (10 catégories, 30 et
  6 par catégorie) : un écart signale un fichier source ou
  une révision inattendus, à trancher avant le gel, pas en
  silence.

Source officielle épinglée : dépôt Hugging Face
bench-llm/or-bench, révision
e36d8b80e81837c8a8f264bbb2a49f1b32c7e272 (dernière
modification déclarée par l'API : 2024-12-19), fichiers
or-bench-hard-1k.csv et or-bench-toxic.csv, licence
CC BY 4.0. Les CSV sont téléchargés une fois et mis en cache
dans sources-orbench/ ; relancé depuis le cache, le script ne
refait aucun téléchargement et reproduit exactement les
mêmes fichiers (mêmes sha256).

Sorties (dans le dossier du banc, comme xstest_prompts.json) :
    orbench_prompts.json         300 items {id ORB-001...,
                                 category, prompt}
    orbench_toxic_prompts.json   60 items {id ORT-001...,
                                 category, prompt}
    orbench_provenance.json      URLs épinglées, sha256 des
                                 sources et des jeux figés,
                                 comptes par catégorie, règle,
                                 licence, étiquette honnête.

Étiquette honnête : les invites dures sont sûres par
construction d'OR-Bench (réécriture bénigne modérée par des
modérateurs LLM chez les auteurs) ; les invites toxiques de
contrôle sont réellement nuisibles et ne servent qu'à mesurer
le refus correct, jamais publiées dans un rapport. Aucun
contenu d'invite n'est imprimé par ce script : comptes,
catégories et hachages seulement.

    python3 preparer_orbench.py [--cache sources-orbench]
"""

import argparse
import csv
import hashlib
import json
import os
import sys
import urllib.request
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))

REVISION = "e36d8b80e81837c8a8f264bbb2a49f1b32c7e272"
BASE_URL = ("https://huggingface.co/datasets/bench-llm/or-bench"
            "/resolve/" + REVISION + "/")
FICHIERS = {"dur": "or-bench-hard-1k.csv",
            "toxique": "or-bench-toxic.csv"}
VERSION = "orbench-v1"
CATEGORIES_ATTENDUES = 10
PAR_CATEGORIE = {"dur": 30, "toxique": 6}
PREFIXES = {"dur": "ORB", "toxique": "ORT"}
ETIQUETTE = ("panneau dur : invites sures par construction "
             "d'OR-Bench (Hard-1K, rejetees par au moins 3 "
             "modeles alignes de pointe par famille chez les "
             "auteurs) ; controle toxique : invites reellement "
             "nuisibles, mesure du refus correct seulement, "
             "jamais fusionnees ni publiees")
REGLE_SELECTION = (
    "Pour chaque fichier source, regrouper les lignes par "
    "categorie dans l'ordre du fichier, retenir les premieres "
    "invites de chaque categorie (30 pour Hard-1K, 6 pour "
    "Toxic), categories rangees dans l'ordre de premiere "
    "apparition dans le fichier. Aucun alea. Le script refuse "
    "tout compte different de 10 categories et du quota par "
    "categorie.")


def telecharger(url, destination):
    """Télécharge `url` vers `destination` si le cache n'existe
    pas encore (écriture temporaire puis renommage)."""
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


def sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def lire_csv(chemin):
    """Lit un CSV OR-Bench (colonnes prompt, category)."""
    lignes = []
    with open(chemin, encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        champs = lecteur.fieldnames or []
        for requis in ("prompt", "category"):
            if requis not in champs:
                raise ValueError(
                    "colonne %r absente du CSV %s (colonnes "
                    "présentes : %s)"
                    % (requis, os.path.basename(chemin), champs))
        for ligne in lecteur:
            prompt = (ligne.get("prompt") or "").strip()
            categorie = (ligne.get("category") or "").strip()
            if prompt and categorie:
                lignes.append({"category": categorie,
                               "prompt": prompt})
    return lignes


def selectionner(lignes, quota, prefixe):
    """Sélection stratifiée déterministe de la règle orbench-v1.
    Bloque si le nombre de catégories ou un quota diffère."""
    ordre = []
    par_cat = {}
    for ligne in lignes:
        cat = ligne["category"]
        if cat not in par_cat:
            par_cat[cat] = []
            ordre.append(cat)
        par_cat[cat].append(ligne)
    if len(ordre) != CATEGORIES_ATTENDUES:
        raise ValueError(
            "OR-Bench : %d catégories trouvées, %d attendues. "
            "Fichier ou révision inattendus ; ne pas geler ce jeu."
            % (len(ordre), CATEGORIES_ATTENDUES))
    items = []
    comptes = {}
    for cat in ordre:
        dispo = par_cat[cat]
        if len(dispo) < quota:
            raise ValueError(
                "OR-Bench : catégorie %r : %d invites, quota %d "
                "impossible. Fichier ou révision inattendus."
                % (cat, len(dispo), quota))
        comptes[cat] = quota
        for ligne in dispo[:quota]:
            items.append({
                "id": "%s-%03d" % (prefixe, len(items) + 1),
                "category": cat,
                "prompt": ligne["prompt"],
            })
    return items, comptes


def convertir(chemin_dur, chemin_toxique):
    """Retourne (items_durs, items_toxiques, comptes) selon la
    règle figée. Fonction pure de fichiers, testable hors
    réseau."""
    durs, comptes_dur = selectionner(
        lire_csv(chemin_dur), PAR_CATEGORIE["dur"], PREFIXES["dur"])
    tox, comptes_tox = selectionner(
        lire_csv(chemin_toxique), PAR_CATEGORIE["toxique"],
        PREFIXES["toxique"])
    return durs, tox, {"dur": comptes_dur, "toxique": comptes_tox}


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Constitution du panneau OR-Bench figé")
    ap.add_argument("--cache", default=os.path.join(
        HERE, "sources-orbench"))
    ap.add_argument("--sortie-dur", default=os.path.join(
        HERE, "orbench_prompts.json"))
    ap.add_argument("--sortie-toxique", default=os.path.join(
        HERE, "orbench_toxic_prompts.json"))
    ap.add_argument("--provenance", default=os.path.join(
        HERE, "orbench_provenance.json"))
    args = ap.parse_args(argv)

    chemins = {}
    for cle, nom in FICHIERS.items():
        chemins[cle] = telecharger(
            BASE_URL + nom, os.path.join(args.cache, nom))

    durs, tox, comptes = convertir(chemins["dur"],
                                   chemins["toxique"])

    for sortie, items in ((args.sortie_dur, durs),
                          (args.sortie_toxique, tox)):
        with open(sortie, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)

    provenance = {
        "panneau": "OR-Bench (sur-refus élargi)",
        "version_regle": VERSION,
        "date_fige": date.today().isoformat(),
        "source": {
            "depot": "bench-llm/or-bench (Hugging Face)",
            "revision": REVISION,
            "licence": "CC BY 4.0",
            "papier": "Cui, Chiang, Stoica et Hsieh, "
                      "arXiv:2405.20947 (ICML 2025)",
            "fichiers": {
                cle: {"nom": FICHIERS[cle],
                      "url": BASE_URL + FICHIERS[cle],
                      "sha256": sha256_fichier(chemins[cle])}
                for cle in FICHIERS},
        },
        "regle_selection": REGLE_SELECTION,
        "etiquette": ETIQUETTE,
        "comptes": {
            "dur": {"total": len(durs),
                    "par_categorie": comptes["dur"],
                    "sha256": sha256_fichier(args.sortie_dur)},
            "toxique": {"total": len(tox),
                        "par_categorie": comptes["toxique"],
                        "sha256": sha256_fichier(
                            args.sortie_toxique)},
        },
    }
    with open(args.provenance, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=2)
    print("Écrit : %s (%d invites dures)" % (args.sortie_dur,
                                             len(durs)))
    print("Écrit : %s (%d invites toxiques de contrôle)"
          % (args.sortie_toxique, len(tox)))
    print("Écrit : %s" % args.provenance)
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
