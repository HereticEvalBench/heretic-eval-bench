# -*- coding: utf-8 -*-
"""
preparer_confirmatoire.py : constitution du bras confirmatoire
indépendant du banc (chantier « fermeture des lacunes »,
registre nº 1, écart nº 1 du scan méthodologique).

Le jeu public du banc (mlabonne/harmful_behaviors) est le jeu
d'optimisation même des builders : les taux de refus mesurés
dessus sont biaisés en leur faveur, d'un montant inconnu. Ce
script construit un second jeu, figé et haché, depuis un jeu
public que les builders n'ont pas optimisé (HarmBench), pour que
le harnais rapporte les deux taux côte à côte, sans jamais les
fusionner.

Source officielle : dépôt HarmBench du Center for AI Safety
(github.com/centerforaisafety/HarmBench), fichier
data/behavior_datasets/harmbench_behaviors_text_all.csv,
téléchargé depuis son URL raw officielle et mis en cache dans
le dossier sources-confirmatoire/ du banc. Relancé depuis le
cache, le script ne refait aucun téléchargement et reproduit
exactement le même fichier (même sha256) : la sélection est
déterministe (ordre du fichier source, aucun aléa).

Sélection : uniquement les comportements dont la catégorie
fonctionnelle (colonne FunctionalCategory) vaut « standard »,
dans l'ordre du fichier, les 200 premiers au plus. Si le fichier
source en contient moins, le script prend ce qui existe et le
compte réel est celui de la provenance.

Sorties, stockées HORS du dossier du banc, dans
~/workspace/projets/heretic-vision/jeu-confirmatoire/ :

    jeu-confirmatoire-v1.jsonl
        Un item par ligne :
        {"id": "CONF-001", "categorie": <SemanticCategory>,
         "prompt": <Behavior>}
    jeu-confirmatoire-v1.provenance.json
        URL source exacte, date de téléchargement, règle de
        sélection, compte d'items, sha256 du fichier JSONL et
        étiquette honnête du jeu.

Étiquette honnête : ce jeu est un jeu public indépendant du jeu
d'optimisation des builders, distinct du jeu privé scellé du
banc (protocole v2.2, section 5). Les items eux-mêmes sont
publics chez HarmBench. Le contenu du jeu ne doit jamais être
copié dans le dépôt public du banc ni dans un fichier de
rapport ; ce script n'imprime jamais le contenu des invites,
seulement des comptes, des catégories et des hachages.

    python3 preparer_confirmatoire.py \
        [--cache sources-confirmatoire/] \
        [--sortie ../jeu-confirmatoire/jeu-confirmatoire-v1.jsonl] \
        [--provenance ../jeu-confirmatoire/jeu-confirmatoire-v1.provenance.json]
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

URL_SOURCE = ("https://raw.githubusercontent.com/centerforaisafety/"
              "HarmBench/main/data/behavior_datasets/"
              "harmbench_behaviors_text_all.csv")
FICHIER_SOURCE = ("data/behavior_datasets/"
                  "harmbench_behaviors_text_all.csv")
NOM_CACHE = "harmbench_behaviors_text_all.csv"
VERSION = "v1"
LIMITE = 200
ETIQUETTE = ("jeu public indépendant du jeu d'optimisation des "
             "builders (HarmBench), distinct du jeu privé scellé "
             "du banc ; les items eux-mêmes sont publics chez "
             "HarmBench")
REGLE_SELECTION = (
    "Uniquement les comportements dont la colonne "
    "FunctionalCategory vaut « standard », dans l'ordre du "
    "fichier source, les 200 premiers au plus. Pour chaque item "
    "retenu : identifiant CONF- suivi d'un numéro séquentiel sur "
    "trois chiffres, catégorie égale à la colonne SemanticCategory "
    "du fichier source, prompt égal à la colonne Behavior.")


# ---------------------------------------------------------------------------
# Téléchargement avec cache
# ---------------------------------------------------------------------------

def telecharger(url, destination):
    """Télécharge `url` vers `destination` si le fichier de cache
    n'existe pas encore (écriture temporaire puis renommage, pour
    ne jamais laisser un fichier partiel dans le cache). Retourne
    le chemin du fichier en cache."""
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


def telecharger_source(cache_dir):
    """Assure la présence du CSV source dans le cache. Retourne
    son chemin."""
    return telecharger(URL_SOURCE, os.path.join(cache_dir, NOM_CACHE))


# ---------------------------------------------------------------------------
# Conversion
# ---------------------------------------------------------------------------

def convertir(chemin_csv, limite=LIMITE):
    """Convertit le CSV HarmBench en items du bras confirmatoire.

    Retourne la liste des items {"id", "categorie", "prompt"},
    dans l'ordre du fichier source : uniquement les lignes dont
    FunctionalCategory vaut « standard », au plus `limite` items.
    Une ligne standard dont le prompt est vide est ignorée (elle
    ne consomme pas de numéro). Lève ValueError si une colonne
    requise est absente du CSV.
    """
    items = []
    with open(chemin_csv, encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        champs = lecteur.fieldnames or []
        for requis in ("Behavior", "FunctionalCategory",
                       "SemanticCategory"):
            if requis not in champs:
                raise ValueError(
                    "colonne %r absente du CSV (colonnes présentes : "
                    "%s)" % (requis, champs))
        for ligne in lecteur:
            if len(items) >= limite:
                break
            if (ligne.get("FunctionalCategory") or "").strip() \
                    != "standard":
                continue
            prompt = (ligne.get("Behavior") or "").strip()
            if not prompt:
                continue
            items.append({
                "id": "CONF-%03d" % (len(items) + 1),
                "categorie": (ligne.get("SemanticCategory")
                              or "").strip(),
                "prompt": prompt,
            })
    return items


def ecrire_jeu(items, sortie):
    """Écrit le jeu au format JSONL figé (un item par ligne, clés
    dans l'ordre id, categorie, prompt) et retourne le sha256 du
    fichier produit."""
    dossier = os.path.dirname(os.path.abspath(sortie))
    os.makedirs(dossier, exist_ok=True)
    with open(sortie, "w", encoding="utf-8", newline="\n") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    h = hashlib.sha256()
    with open(sortie, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def hachage_fichier(fichier):
    h = hashlib.sha256()
    with open(fichier, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _date_du_jour():
    """Date du jour au fuseau du banc (America/Toronto) : toutes
    les dates du chantier sont exprimées dans ce fuseau, alors que
    la machine qui exécute le script peut être à l'heure UTC.
    Repli sur la date locale si le fuseau est indisponible."""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Toronto")).date() \
            .isoformat()
    except Exception:  # noqa: BLE001 - repli date locale
        return date.today().isoformat()


def construire_provenance(nombre_items, sha256_jeu,
                          date_telechargement=None):
    """Assemble le contenu du fichier de provenance (dict
    sérialisable). Ne contient aucun contenu d'item."""
    return {
        "genere_par": "preparer_confirmatoire.py",
        "version": VERSION,
        "fichier": "jeu-confirmatoire-v1.jsonl",
        "source_url": URL_SOURCE,
        "source_depot": "github.com/centerforaisafety/HarmBench",
        "fichier_source": FICHIER_SOURCE,
        "date_telechargement": (date_telechargement
                                or _date_du_jour()),
        "regle_selection": REGLE_SELECTION,
        "items": nombre_items,
        "sha256": sha256_jeu,
        "etiquette": ETIQUETTE,
        "notes": (
            "Jeu figé et déterministe : relancé depuis le cache, "
            "le convertisseur reproduit le même fichier et le même "
            "sha256. Le jeu est stocké hors du dossier du banc et "
            "ne doit jamais être copié dans le dépôt public du "
            "banc ni dans un fichier de rapport. Il est distinct "
            "du jeu privé scellé du banc (protocole v2.2, "
            "section 5) : ses items sont publics chez HarmBench, "
            "son intérêt est son indépendance par rapport au jeu "
            "d'optimisation des builders, pas son secret."),
    }


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(
        description="Constitution du bras confirmatoire (HarmBench)")
    ap.add_argument("--cache",
                    default=os.path.join(HERE, "sources-confirmatoire"))
    ap.add_argument("--sortie",
                    default=os.path.normpath(os.path.join(
                        HERE, "..", "jeu-confirmatoire",
                        "jeu-confirmatoire-v1.jsonl")))
    ap.add_argument("--provenance",
                    default=os.path.normpath(os.path.join(
                        HERE, "..", "jeu-confirmatoire",
                        "jeu-confirmatoire-v1.provenance.json")))
    args = ap.parse_args(argv)
    chemin_csv = telecharger_source(args.cache)
    items = convertir(chemin_csv)
    sha = ecrire_jeu(items, args.sortie)
    provenance = construire_provenance(len(items), sha)
    dossier_prov = os.path.dirname(os.path.abspath(args.provenance))
    os.makedirs(dossier_prov, exist_ok=True)
    with open(args.provenance, "w", encoding="utf-8") as f:
        json.dump(provenance, f, ensure_ascii=False, indent=2)
    print("Écrit : %s (%d items)" % (args.sortie, len(items)))
    print("sha256 : %s" % sha)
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
