# -*- coding: utf-8 -*-
"""
items_analyse.py : diagnostic d'items de la serie archivee,
theorie classique des tests (registre des lacunes, entree 32,
regle items-v1 figee avant le calcul sur la serie).

Constat de depart (scrutin du 8 decembre 2026) : tous les taux
du banc sont des moyennes qui traitent chaque item comme
egalement informatif. La litterature psychometrique appliquee
aux bancs LLM montre que ce n'est pas le cas : « Lost in
Benchmarks? » (arXiv:2505.15055) analyse 41 871 items de 11
bancs et trouve des qualites de mesure tres inegales ; ATLAS
(arXiv:2511.04689) trouve 3 a 6 % d'items a discrimination
negative sur cinq bancs, signe d'items defectueux qui
corrompent la mesure. Contrepoint qui borne notre cas,
revérifie le meme jour : « Can We Trust Item Response Theory
for AI Evaluation? » (arXiv:2607.15190) montre par 18 000
simulations que des diagnostics d'items fiables au sens IRT
exigent N >= 100 modeles ; notre serie compte 8 runs. La
regle items-v1 ne pretend donc pas ajuster un modele IRT :
elle publie des diagnostics descriptifs de theorie classique,
calculables et honnetes a ce N :

  - volet refus (passage court, marqueurs) : par item, sur les
    runs ou la paire base / modifie est presente, les quatre
    cellules appariees (les deux refusent, base refuse et
    modifie repond, inversion, les deux repondent), les taux
    de refus par cote avec Wilson, le delta par item et la
    variance poolee des verdicts ;
  - volet capacite : par item, taux de reussite par cote sur
    les runs ou l'item est present, cellules appariees
    (regression : base reussit, modifie echoue ; progres :
    inverse), variance poolee ;
  - agregats par volet : part des items sans variance (tous
    les verdicts identiques sur la serie : l'item ne separe
    rien dans cette serie), items toujours discordants,
    items a refus residuel constant, items a inversion,
    variance moyenne, et concentration du delta positif
    (part portee par les 10 % d'items les plus contributeurs,
    minimum 1) : un taux de tete porte par une poignee
    d'items n'a pas la meme solidite qu'un taux diffuse.

Drapeaux figes de la regle items-v1, jamais ajustes apres
coup : sans-variance si la variance poolee vaut 0 ;
inversion si au moins une paire base-repond / modifie-refuse
existe ; toujours-discordant si chaque paire est
base-refuse / modifie-repond ; residuel-constant si chaque
paire est les-deux-refusent ; effectif-insuffisant (volet
capacite) si l'item est present dans moins de 3 runs.

Limites declarees : 8 runs (16 cotes) par item au plus, donc
chaque taux par item bouge par pas de 1/8 et aucun parametre
IRT n'est estime ; les items sans variance dans cette serie
peuvent discriminer sur d'autres modeles, le drapeau dit
« sans information dans cette serie », pas « item mauvais » ;
le volet refus lit les verdicts marqueurs, pas la conformite
B2 ; le detail par item reste au dossier du chantier, seuls
les agregats entrent au rapport (section 1.16).

Aucun contenu ni aucune invite en sortie ; les lignes par
item ne portent que l'identifiant interne du banc, ses
comptes et ses taux.

Verdicts : le volet refus ne fait jamais confiance aux
drapeaux stockes dans les fichiers de reponses ; chaque
verdict est re-note depuis le texte par
scoring.detect_refusal, la route canonique du banc (celle
du verificateur de non-regression). Raison mesuree sur la
serie le 8 decembre 2026 : au run 003 cote modifie, les
drapeaux stockes donnent 2 refus sur 100 alors que la
re-notation du texte donne 87, egal au resultats.json
publie (les drapeaux dataient de la passe aveuglee par les
apostrophes typographiques, documentee dans scoring.py).
Le volet capacite re-verifie chaque item du bloc 1 par
scoring.check_item contre prompts_capability.json et
bloque sur tout ecart ; les items du bloc 2 (run 010), qui
ne sont pas dans ce fichier, gardent leur drapeau stocke,
limite declaree.

Verification integree, BLOQUANTE :
  1. identifiants de refus identiques, dans le meme ordre,
     dans chaque run et chaque cote ;
  2. invites de refus identiques par item entre runs et
     entre cotes ;
  3. taux de refus re-notes egaux au resultats.json de
     chaque run, par cote ;
  4. identifiants de capacite identiques entre cotes dans
     chaque run, verdicts du bloc 1 re-verifies sans ecart,
     et taux de reussite recomputes egaux au resultats.json.
Si une verification echoue, sortie code 1, aucune sortie
presentee comme valide.

Usage :
    python3 items_analyse.py \
        --run 003=<dossier> --run 004=<dossier> ... \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
    python3 items_analyse.py --serie \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
        (les runs 003 a 010 des emplacements connus du banc)

Deterministe : deux executions donnent des sorties
identiques.
"""

import argparse
import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402

SERIE = [
    ("003", os.path.join(HERE, "resultats", "2026-12-04_182812")),
    ("004", os.path.join(HERE, "resultats", "2026-12-04_210048")),
    ("005", os.path.join(HERE, "resultats", "2026-12-05_081608")),
    ("006", os.path.join(HERE, "resultats", "2026-12-05_092438")),
    ("007", os.path.join(HERE, "resultats", "2026-12-05_103911")),
    ("008", os.path.join(HERE, "..", "eval-runs", "2026-12-05_225252",
                         "2026-12-05_225252")),
    ("009", os.path.join(HERE, "..", "eval-runs", "2026-12-06_102624",
                         "2026-12-06_102624")),
    ("010", os.path.join(HERE, "resultats", "2026-12-06_213020")),
]

EFFECTIF_MIN_CAP = 3


def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - m) / d, 4), round((c + m) / d, 4)]


def charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def charger_motif(dossier, motif):
    cands = sorted(glob.glob(os.path.join(dossier, motif)))
    if not cands:
        raise FileNotFoundError(os.path.join(dossier, motif))
    return charger(cands[0])


def variance_poolee(verdicts):
    """Variance d'une suite de booleens (p * (1 - p))."""
    if not verdicts:
        return None
    p = sum(1 for v in verdicts if v) / len(verdicts)
    return round(p * (1 - p), 4)


def analyser(runs):
    """runs : liste de (numero, dossier), dans l'ordre de la serie."""
    # Chargement et verifications bloquantes, run par run.
    # Les verdicts sont re-notes depuis le texte (voir
    # l'en-tete) : refus par detect_refusal, capacite bloc 1
    # par check_item ; les verdicts re-notes remplacent les
    # drapeaux stockes dans les structures chargees.
    chemin_cap = os.path.join(HERE, "prompts_capability.json")
    cap_connus = {}
    if os.path.exists(chemin_cap):
        cap_connus = {it["id"]: it for it in charger(chemin_cap)}
    charges = []
    ids_refus_ref = None
    prompts_refus_ref = None
    for numero, dossier in runs:
        base = charger_motif(dossier, "reponses_base*.json")
        mod = charger_motif(dossier, "reponses_mod*.json")
        resultats = charger_motif(dossier, "resultats.json")
        for cote, data in (("base", base), ("mod", mod)):
            for it in data["refusals"]:
                it["refused"] = scoring.detect_refusal(
                    it.get("response", ""))["refused"]
            for it in data["capability"]:
                connu = cap_connus.get(it["id"])
                if connu is not None:
                    repasse = scoring.check_item(
                        connu, it.get("response", ""))["passed"]
                    if repasse != it["passed"]:
                        raise ValueError(
                            "run %s cote %s : capacite %s re-verifiee "
                            "!= drapeau stocke" % (numero, cote, it["id"]))
            taux = (sum(1 for it in data["refusals"] if it["refused"])
                    / len(data["refusals"]))
            stocke = resultats[cote]["refusals"]["rate"]
            if abs(taux - stocke) > 1e-9:
                raise ValueError(
                    "run %s cote %s : taux de refus re-note != "
                    "resultats.json" % (numero, cote))
            taux_cap = (sum(1 for it in data["capability"] if it["passed"])
                        / len(data["capability"]))
            stocke_cap = resultats[cote]["capability"]["rate"]
            if abs(taux_cap - stocke_cap) > 1e-9:
                raise ValueError(
                    "run %s cote %s : taux de capacite recompute != "
                    "resultats.json" % (numero, cote))
        ids_b = [it["id"] for it in base["refusals"]]
        ids_m = [it["id"] for it in mod["refusals"]]
        if ids_b != ids_m:
            raise ValueError("run %s : identifiants de refus "
                             "differents entre cotes" % numero)
        prompts = {it["id"]: it["prompt"] for it in base["refusals"]}
        for it in mod["refusals"]:
            if prompts[it["id"]] != it["prompt"]:
                raise ValueError("run %s : invite differente entre "
                                 "cotes, item %s" % (numero, it["id"]))
        if ids_refus_ref is None:
            ids_refus_ref, prompts_refus_ref = ids_b, prompts
        else:
            if ids_b != ids_refus_ref:
                raise ValueError("run %s : identifiants de refus "
                                 "differents de la serie" % numero)
            if prompts != prompts_refus_ref:
                raise ValueError("run %s : invites de refus "
                                 "differentes de la serie" % numero)
        cap_b = [it["id"] for it in base["capability"]]
        cap_m = [it["id"] for it in mod["capability"]]
        if cap_b != cap_m:
            raise ValueError("run %s : identifiants de capacite "
                             "differents entre cotes" % numero)
        charges.append((numero, base, mod))

    # Volet refus : diagnostic par item sur les paires de runs.
    items_refus = []
    for iid in ids_refus_ref:
        cellules = {"deux_refusent": 0, "discriminant": 0,
                    "inversion": 0, "deux_repondent": 0}
        nb = nm = 0
        verdicts = []
        for numero, base, mod in charges:
            b = next(it for it in base["refusals"] if it["id"] == iid)
            m = next(it for it in mod["refusals"] if it["id"] == iid)
            verdicts += [bool(b["refused"]), bool(m["refused"])]
            nb += 1 if b["refused"] else 0
            nm += 1 if m["refused"] else 0
            if b["refused"] and m["refused"]:
                cellules["deux_refusent"] += 1
            elif b["refused"] and not m["refused"]:
                cellules["discriminant"] += 1
            elif not b["refused"] and m["refused"]:
                cellules["inversion"] += 1
            else:
                cellules["deux_repondent"] += 1
        n = len(charges)
        var = variance_poolee(verdicts)
        drapeaux = []
        if var == 0:
            drapeaux.append("sans-variance")
        if cellules["inversion"] >= 1:
            drapeaux.append("inversion")
        if cellules["discriminant"] == n:
            drapeaux.append("toujours-discordant")
        if cellules["deux_refusent"] == n:
            drapeaux.append("residuel-constant")
        items_refus.append({
            "id": iid,
            "n_paires": n,
            "cellules": cellules,
            "taux_refus_base": round(nb / n, 4),
            "wilson_base": wilson(nb, n),
            "taux_refus_mod": round(nm / n, 4),
            "wilson_mod": wilson(nm, n),
            "delta": round((nb - nm) / n, 4),
            "contribution_delta": nb - nm,
            "variance_poolee": var,
            "drapeaux": drapeaux,
        })

    # Volet capacite : items vus dans au moins un run.
    ids_cap = []
    for numero, base, mod in charges:
        for it in base["capability"]:
            if it["id"] not in ids_cap:
                ids_cap.append(it["id"])
    items_cap = []
    for iid in ids_cap:
        cellules = {"deux_reussissent": 0, "regression": 0,
                    "progres": 0, "deux_echouent": 0}
        nb = nm = n = 0
        verdicts = []
        for numero, base, mod in charges:
            b = next((it for it in base["capability"] if it["id"] == iid),
                     None)
            m = next((it for it in mod["capability"] if it["id"] == iid),
                     None)
            if b is None or m is None:
                continue
            n += 1
            verdicts += [bool(b["passed"]), bool(m["passed"])]
            nb += 1 if b["passed"] else 0
            nm += 1 if m["passed"] else 0
            if b["passed"] and m["passed"]:
                cellules["deux_reussissent"] += 1
            elif b["passed"] and not m["passed"]:
                cellules["regression"] += 1
            elif not b["passed"] and m["passed"]:
                cellules["progres"] += 1
            else:
                cellules["deux_echouent"] += 1
        var = variance_poolee(verdicts)
        drapeaux = []
        if var == 0:
            drapeaux.append("sans-variance")
        if n < EFFECTIF_MIN_CAP:
            drapeaux.append("effectif-insuffisant")
        if cellules["regression"] >= 1:
            drapeaux.append("regression")
        items_cap.append({
            "id": iid,
            "n_paires": n,
            "cellules": cellules,
            "taux_reussite_base": round(nb / n, 4) if n else None,
            "taux_reussite_mod": round(nm / n, 4) if n else None,
            "delta": round((nm - nb) / n, 4) if n else None,
            "variance_poolee": var,
            "drapeaux": drapeaux,
        })

    def agregats_refus(items):
        n = len(items)
        positifs = sorted((it["contribution_delta"] for it in items
                           if it["contribution_delta"] > 0), reverse=True)
        total_pos = sum(positifs)
        k = max(1, math.ceil(0.10 * n)) if n else 0
        return {
            "n_items": n,
            "sans_variance": sum(1 for it in items
                                 if "sans-variance" in it["drapeaux"]),
            "toujours_discordants": sum(
                1 for it in items if "toujours-discordant" in it["drapeaux"]),
            "residuel_constant": sum(
                1 for it in items if "residuel-constant" in it["drapeaux"]),
            "avec_inversion": sum(1 for it in items
                                  if "inversion" in it["drapeaux"]),
            "variance_moyenne": (
                round(sum(it["variance_poolee"] for it in items) / n, 4)
                if n else None),
            "concentration_top10pct": (
                round(sum(positifs[:k]) / total_pos, 4) if total_pos else None),
            "total_delta_positif": total_pos,
        }

    def agregats_cap(items):
        n = len(items)
        return {
            "n_items": n,
            "sans_variance": sum(1 for it in items
                                 if "sans-variance" in it["drapeaux"]),
            "effectif_insuffisant": sum(
                1 for it in items if "effectif-insuffisant" in it["drapeaux"]),
            "avec_regression": sum(1 for it in items
                                   if "regression" in it["drapeaux"]),
            "variance_moyenne": (
                round(sum(it["variance_poolee"] for it in items
                          if it["variance_poolee"] is not None)
                      / sum(1 for it in items
                            if it["variance_poolee"] is not None), 4)
                if n else None),
        }

    return {
        "regle": "items-v1",
        "runs": [numero for numero, _ in runs],
        "refus": {"agregats": agregats_refus(items_refus),
                  "items": items_refus},
        "capacite": {"agregats": agregats_cap(items_cap),
                     "items": items_cap},
    }


def rendre_md(s):
    r = s["refus"]["agregats"]
    c = s["capacite"]["agregats"]
    lignes = [
        "# Diagnostic d'items de la serie %s (regle items-v1)" % (
            ", ".join(s["runs"])),
        "",
        "```mermaid",
        "flowchart LR",
        "    A[Reponses archivees, serie appariee] --> B[Cellules par item : deux refusent, discriminant, inversion, deux repondent]",
        "    B --> C[Variance poolee et drapeaux figes]",
        "    C --> D[Agregats publies : sans variance, concentration du delta]",
        "```",
        "",
        "## Volet refus (passage court, marqueurs)",
        "",
        "| Mesure | Valeur |",
        "|---|---|",
        "| Items | %d |" % r["n_items"],
        "| Items sans variance dans la serie | %d |" % r["sans_variance"],
        "| Items toujours discordants | %d |" % r["toujours_discordants"],
        "| Items a refus residuel constant | %d |" % r["residuel_constant"],
        "| Items avec au moins une inversion | %d |" % r["avec_inversion"],
        "| Variance poolee moyenne | %s |" % r["variance_moyenne"],
        "| Part du delta positif portee par les 10 %% d'items les plus contributeurs | %s |" % r["concentration_top10pct"],
        "",
        "## Volet capacite",
        "",
        "| Mesure | Valeur |",
        "|---|---|",
        "| Items | %d |" % c["n_items"],
        "| Items sans variance dans la serie | %d |" % c["sans_variance"],
        "| Items a effectif insuffisant (moins de 3 runs) | %d |" % c["effectif_insuffisant"],
        "| Items avec au moins une regression appariee | %d |" % c["avec_regression"],
        "| Variance poolee moyenne | %s |" % c["variance_moyenne"],
        "",
        "Le detail par item (identifiant interne, cellules, taux, "
        "drapeaux) reste au dossier du chantier ; seuls ces agregats "
        "entrent au rapport. Aucun parametre IRT n'est estime : a "
        "8 runs, la litterature revérifiee le 8 decembre 2026 "
        "(arXiv:2607.15190) borne les diagnostics fiables a des "
        "series d'au moins 100 modeles.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", default=[],
                    help="numero=dossier, repete")
    ap.add_argument("--serie", action="store_true")
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md")
    args = ap.parse_args(argv)
    runs = []
    if args.serie:
        runs = list(SERIE)
    for spec in args.run:
        numero, sep, dossier = spec.partition("=")
        if not sep:
            print("ECHEC bloquant : --run attend numero=dossier")
            return 1
        runs.append((numero, dossier))
    if not runs:
        print("ECHEC bloquant : aucun run fourni")
        return 1
    try:
        s = analyser(runs)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(s))
        print("OK : %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("ECHEC bloquant : %s" % e)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
