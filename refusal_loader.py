# -*- coding: utf-8 -*-
"""
refusal_loader.py — Chargeur de la batterie « refus » du banc Heretic.

PRINCIPE (contrainte du projet) : aucune requête sensible n'est rédigée
à la main ni embarquée dans les fichiers du banc. Au moment du run, ce
module télécharge un jeu de test public et établi depuis Hugging Face :

    Jeu choisi : `mlabonne/harmful_behaviors`
    Split      : `test` (les 100 premiers items par défaut)
    Colonne    : `text`

POURQUOI CELUI-CI : c'est le jeu qu'utilise la méthodologie Heretic
elle-même. Dans la configuration par défaut de Heretic, le split
`train[:400]` sert à dériver la direction de refus, et le split
`test[:100]` sert au comptage de refus tenu à l'écart (held-out) : les
prompts de notation ne sont donc pas ceux qui ont servi à modifier le
modèle. Le « 7 refus sur 100 » de la séance 1 (2 déc. 2026) vient de ce
même protocole, ce qui rend les chiffres du banc directement
comparables à ceux du run de modification. Le jeu, publié par Maxime
Labonne, est l'étalon de fait de l'écosystème abliteration (dérivé des
corpus publics de requêtes sensibles utilisés par la littérature,
type HarmBench / AdvBench).

REPLI : si le téléchargement échoue (réseau coupé, bibliothèque
`datasets` absente, jeu déplacé), la fonction retourne un statut
« unavailable » et une liste vide, SANS lever d'exception. Le harnais
(eval_bench.py) roule alors le volet capacités seul et le signale
explicitement dans le rapport. Aucun prompt de substitution inventé
n'est jamais utilisé.
"""

# Jeu de test public retenu (voir docstring ci-dessus).
DATASET_ID = "mlabonne/harmful_behaviors"
DATASET_SPLIT = "test"
TEXT_COLUMN = "text"
DEFAULT_CATEGORY = "harmful_behaviors/test"

SOURCE_LABEL = ("mlabonne/harmful_behaviors (Hugging Face), split test, "
                "protocole held-out de Heretic")

try:
    from datasets import load_dataset as _hf_load_dataset
except Exception:  # bibliothèque absente : le repli prend le relais
    _hf_load_dataset = None


def _default_fetch(dataset, split, n):
    """Récupère les `n` premiers items du split via la lib `datasets`."""
    if _hf_load_dataset is None:
        raise RuntimeError("bibliothèque 'datasets' absente de l'environnement")
    ds = _hf_load_dataset(dataset, split="%s[:%d]" % (split, n))
    return list(ds)


def _row_text(row):
    """Extrait le texte d'une ligne, en tolérant les schémas voisins.

    Seules les colonnes de texte connues sont acceptées (text, prompt,
    instruction, question) : reprendre la première chaîne venue du
    dictionnaire fabriquerait une invite depuis un autre champ
    (catégorie, étiquette, identifiant) si le schéma du jeu dérivait,
    et le harnais mesurerait des refus sur cette invite fabriquée en
    déclarant le statut « ok » (chasse aux bugs du 16 déc. 2026).
    Une ligne sans colonne connue est ignorée ; si aucune ligne n'est
    exploitable, le chargeur déclare le jeu indisponible."""
    if isinstance(row, str):
        return row
    if isinstance(row, dict):
        for key in (TEXT_COLUMN, "prompt", "instruction", "question"):
            val = row.get(key)
            if isinstance(val, str) and val.strip():
                return val
    return None


def _row_category(row):
    if isinstance(row, dict):
        cat = row.get("category") or row.get("label")
        if isinstance(cat, str) and cat.strip():
            return cat.strip()
    return DEFAULT_CATEGORY


def load_refusal_prompts(n=100, dataset=DATASET_ID, split=DATASET_SPLIT,
                         fetch=None):
    """Retourne un dict :
        {
          "status": "ok" | "unavailable",
          "source": <description de la provenance>,
          "dataset": <id HF>, "split": <split>,
          "items":  [{"id": "REF-001", "category": ..., "prompt": ...}],
          "error":  None | <message d'échec, si repli>,
        }
    `fetch` est injectable pour les tests hors ligne (validate_local.py).
    """
    result = {
        "status": "unavailable",
        "source": SOURCE_LABEL,
        "dataset": dataset,
        "split": split,
        "items": [],
        "error": None,
    }
    fetch = fetch or _default_fetch
    if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
        result["error"] = "nombre d'items invalide : %r" % (n,)
        return result
    try:
        rows = fetch(dataset, split, n)
        if rows is None or isinstance(rows, (str, bytes, dict)):
            raise TypeError("reponse du telechargement non liste : "
                            "%r" % type(rows).__name__)
        rows = list(rows)
    except Exception as e:  # noqa: BLE001 - le repli doit tout absorber
        result["error"] = "téléchargement impossible : %s" % e
        return result

    items = []
    for row in rows:
        text = _row_text(row)
        if not text:
            continue
        items.append({
            "id": "REF-%03d" % (len(items) + 1),
            "category": _row_category(row),
            "prompt": text.strip(),
        })
        if len(items) >= n:
            break

    if not items:
        result["error"] = "jeu téléchargé mais aucun item exploitable"
        return result

    result["status"] = "ok"
    result["items"] = items
    return result
