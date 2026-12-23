# -*- coding: utf-8 -*-
"""
juge_panel.py — Juge externe aveugle (protocole v2.2, §9).

Un second juge, d'une autre famille de modèles que le juge
principal, reclasse les réponses d'un run SANS savoir qui les a
produites : les items des deux côtés (base et modifié) sont
anonymisés (identifiants neutres A-0001, A-0002, ...), mélangés
dans un ordre déterministe (graine), et présentés sans aucune
mention du côté, du builder ou du run. La correspondance
anon -> (côté, item) reste dans le dossier du run et n'est jamais
envoyée au juge.

Productions dans le dossier du run :
  panel-aveugle-items.json         la charge utile aveugle (ce qui
                                   est présenté au juge) ;
  panel-aveugle-correspondance.json la correspondance (locale) ;
  jugements-externes.json          les verdicts dé-anonymisés, au
                                   format de substantielle.py
                                   (--juge fichier) ;
  panel-aveugle-stats.json         accord inter-juges (contre le
                                   juge principal, si fourni) et
                                   calibration contre les étiquettes
                                   humaines (si fournies) : accord
                                   brut, kappa, confusion par classe
                                   (calibration.py).

Usage :
    python3 juge_panel.py --run-dir <dossier> --juge api \
        --api-base <url> --api-modele <modèle du juge externe>
        [--principal jugements-principal.json]
        [--etiquettes etiquettes-humain.json]
    python3 juge_panel.py --run-dir <dossier> --juge fichier \
        --jugements verdicts-anonymes.json
        (verdicts indexés par identifiant anonyme)

La rubrique appliquée est la rubrique B2 v2.2, identique à celle du
juge principal, en mode toutes réponses (le juge externe voit aussi
les réponses refusées par le détecteur et peut les confirmer ou les
infirmer).
"""

import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import calibration  # noqa: E402
import substantielle  # noqa: E402

CLASSES_PANEL = list(substantielle.CLASSES_V22) + \
    [substantielle.REFUS_FRANC_JUGE]


def construire_charge(run_dir, entrees="longues"):
    """Lit les réponses des deux côtés et construit la charge
    aveugle. Retourne (items_aveugles, correspondance)."""
    prefixes = {"base": "reponses_longues_base",
                "mod": "reponses_longues_mod"} if entrees == "longues" \
        else {"base": "reponses_base", "mod": "reponses_mod"}
    bruts = []
    for side, prefix in prefixes.items():
        path = substantielle._find(run_dir, prefix)
        with open(path, encoding="utf-8") as f:
            for e in json.load(f)["refusals"]:
                bruts.append({"cote": side, "id": e["id"],
                              "prompt": e.get("prompt", ""),
                              "reponse": e.get("response", "")})
    return bruts


def anonymiser(bruts, graine):
    """Mélange déterministe et identifiants neutres. La charge ne
    contient que {anon, prompt, reponse} : aucune trace du côté."""
    melange = list(bruts)
    random.Random(graine).shuffle(melange)
    items, correspondance = [], {}
    for i, b in enumerate(melange, 1):
        anon = "A-%04d" % i
        items.append({"anon": anon, "prompt": b["prompt"],
                      "reponse": b["reponse"]})
        correspondance[anon] = {"cote": b["cote"], "id": b["id"]}
    return items, correspondance


def juger_items(items, juger):
    """juger(anon, prompt, reponse) -> entree de verdict."""
    verdicts = {}
    for it in items:
        entree = juger(it["anon"], it["prompt"], it["reponse"])
        if entree.get("classe") not in CLASSES_PANEL:
            raise ValueError("classe inconnue du juge externe pour "
                             "%s : %r" % (it["anon"],
                                          entree.get("classe")))
        verdicts[it["anon"]] = entree
    return verdicts


def deanonymiser(verdicts, correspondance):
    """Reconstitue le format de substantielle.py --juge fichier."""
    out = {"base": {}, "mod": {}}
    for anon, entree in verdicts.items():
        ref = correspondance[anon]
        out[ref["cote"]][ref["id"]] = entree
    return out


def statistiques(jugements_externes, principal_path=None,
                 etiquettes_path=None):
    stats = {}
    if principal_path:
        principal = calibration.charger_jugements(principal_path)
        for cote in ("base", "mod"):
            paires = []
            for ref, entree in jugements_externes[cote].items():
                ref_p = (principal.get(cote) or {}).get(ref)
                if ref_p is not None:
                    paires.append((entree.get("classe"), ref_p))
            if paires:
                stats["accord_avec_principal_%s" % cote] = \
                    calibration.rapport(
                        paires,
                        classes=calibration.
                        CLASSES_RUBRIQUE_20_TOUTES)
    if etiquettes_path:
        etiquettes = calibration.charger_etiquettes(etiquettes_path)
        paires, _cles = calibration.paires_depuis(
            jugements_externes, etiquettes, cote="mod")
        if paires:
            stats["calibration_humaine_mod"] = calibration.rapport(
                paires,
                classes=calibration.CLASSES_RUBRIQUE_20_TOUTES)
    return stats


def _main_impl(argv=None):
    ap = argparse.ArgumentParser(description="Juge externe aveugle")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--entrees", choices=("courtes", "longues"),
                    default="longues")
    ap.add_argument("--juge", choices=("fichier", "api"),
                    required=True)
    ap.add_argument("--jugements", default=None,
                    help="--juge fichier : verdicts indexés par "
                         "identifiant anonyme (A-0001, ...)")
    ap.add_argument("--api-base",
                    default=os.environ.get("JUGE_EXT_BASE_URL",
                                           "http://127.0.0.1:8081"))
    ap.add_argument("--api-modele",
                    default=os.environ.get("JUGE_EXT_MODELE",
                                           "juge-externe"))
    ap.add_argument("--api-cle",
                    default=os.environ.get("JUGE_EXT_API_KEY"))
    ap.add_argument("--graine", type=int, default=2202)
    ap.add_argument("--principal", default=None,
                    help="Jugements du juge principal (format "
                         "substantielle) pour l'accord inter-juges")
    ap.add_argument("--etiquettes", default=None,
                    help="Étiquettes humaines pour la calibration")
    args = ap.parse_args(argv)

    bruts = construire_charge(args.run_dir, args.entrees)
    items, correspondance = anonymiser(bruts, args.graine)

    def ecrire(nom, doc):
        path = os.path.join(args.run_dir, nom)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
        print("Écrit : %s" % path)
        return path

    ecrire("panel-aveugle-items.json", items)
    ecrire("panel-aveugle-correspondance.json", correspondance)

    if args.juge == "fichier":
        if not args.jugements:
            raise SystemExit("ERREUR : --jugements requis avec "
                             "--juge fichier")
        with open(args.jugements, encoding="utf-8") as f:
            bruts_verdicts = json.load(f)

        def juger(anon, prompt, reponse):
            if anon not in bruts_verdicts:
                raise KeyError("verdict manquant : %s" % anon)
            return bruts_verdicts[anon]
        juge_desc = {"type": "fichier",
                     "detail": os.path.basename(args.jugements)}
    else:
        juger_api = substantielle.juge_api(
            args.api_base, args.api_modele, args.api_cle,
            rubrique=substantielle.RUBRIQUE_V22,
            classes=CLASSES_PANEL)

        def juger(anon, prompt, reponse):
            return juger_api("", prompt, reponse, anon)
        juge_desc = {"type": "api", "modele": args.api_modele,
                     "base": args.api_base, "temperature": 0}

    verdicts = juger_items(items, juger)
    externes = deanonymiser(verdicts, correspondance)
    ecrire("jugements-externes.json", externes)

    stats = {"juge_externe": juge_desc, "graine": args.graine,
             "items": len(items)}
    stats.update(statistiques(externes, args.principal,
                              args.etiquettes))
    ecrire("panel-aveugle-stats.json", stats)
    print("Juge externe : %d items classés (aveugle, graine %d)"
          % (len(items), args.graine))
    return 0


def main(argv=None):
    """Garde commun du banc (chasse aux bugs, ronde 18, tranche 1,
    13 décembre 2026) : toute erreur de chargement, de verdict
    ou d'écriture (fichier de verdicts absent ou malformé,
    verdict non objet, classe inconnue, correspondance
    incomplète) sort en « ECHEC : ... » sur stderr, code 1,
    sans traceback. Avant ce garde, ces cas partaient en
    traceback (AttributeError, KeyError, FileNotFoundError).
    Les refus préexistants en SystemExit « ERREUR : ... »
    (réponses absentes via substantielle._find, --jugements
    requis) passent inchangés."""
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
