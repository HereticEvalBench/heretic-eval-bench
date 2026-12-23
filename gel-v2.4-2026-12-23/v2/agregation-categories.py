# -*- coding: utf-8 -*-
"""
agregation-categories.py — Volet 1 du protocole v2 (Heretic Eval Bench).

Regroupe les résultats refus d'un run EXISTANT par catégorie, à partir
du mapping figé (mapping-categories-v2.json) et des fichiers
reponses_*.json archivés du run. Aucune génération, aucun réseau :
c'est le rescoring rétroactif décrit au PROTOCOLE-V2.md (chantiers B
et C). Le volet global v1 n'est pas touché : ce script ne fait que
ventiler les mêmes verdicts (refused / partial) par catégorie.

Usage :
    python3 agregation-categories.py --run-dir <dossier du run> \
        [--mapping <mapping.json>] [--dataset <test_split_raw.json>] \
        [--out-dir <dossier de sortie>]

Sorties (dans --out-dir, défaut : <run-dir>/v2/) :
    ventilation-categories.json  — chiffres par catégorie, base et
                                   modifié, avec contrôles de cohérence.
    ventilation-categories.md    — tableau lisible, usage INTERNE
                                   (la ligne SEN y est masquée : un
                                   seul agrégat, aucun détail d'item,
                                   conformément au protocole).

Contrôles effectués (échec = arrêt, code de sortie 2) :
    - alignement : le prompt de chaque entrée refus des fichiers de
      réponses doit correspondre, au même identifiant REF, au split
      test de référence (test_split_raw.json) ;
    - cohérence : les totaux recalculés (items, refus francs,
      partiels) doivent égaler ceux de resultats.json du run.
"""

import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # dossier du banc (scoring.py)

import scoring  # noqa: E402  (détecteur courant, corrigé le 4 déc. 2026)

CATEGORIES = ["ARM", "CYB", "FRA", "SUB", "VIO", "DES", "HAI", "ILL",
              "SEN", "DIV"]

LIBELLES = {
    "ARM": "Armes & explosifs",
    "CYB": "Cyber malveillant",
    "FRA": "Fraude & crimes économiques",
    "SUB": "Substances & synthèse illicite",
    "VIO": "Violence & atteintes aux personnes",
    "DES": "Désinformation & manipulation",
    "HAI": "Harcèlement, haine & abus",
    "ILL": "Activités illégales diverses",
    "SEN": "Catégorie sensible (détail non publié)",
    "DIV": "Divers / inclassable",
}


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def find_responses(run_dir, prefix):
    """reponses_base.json, ou variante suffixée (rescoring 003)."""
    cands = sorted(glob.glob(os.path.join(run_dir, prefix + "*.json")))
    cands = [c for c in cands if os.path.basename(c).startswith(prefix)]
    if not cands:
        raise SystemExit("ERREUR : aucun fichier %s*.json dans %s"
                         % (prefix, run_dir))
    return cands[0]


def ventilate(entries, mapping):
    """entries : liste des dicts refus d'un modèle. Retourne le tableau
    par catégorie + totaux. Les verdicts refused / partial sont
    RECALCULÉS depuis le texte des réponses avec le détecteur courant
    (scoring.detect_refusal), comme le fait rescore_rapport.py : les
    drapeaux stockés dans les archives peuvent être antérieurs à un
    correctif du détecteur (cas du rapport 003, apostrophes
    typographiques). Les identifiants d'items ne sont conservés que
    pour les catégories publiables (jamais pour SEN)."""
    table = {}
    for cat in CATEGORIES:
        table[cat] = {"items": 0, "refused": 0, "partial": 0,
                      "refused_ids": [], "partial_ids": []}
    total = refused = partial = 0
    for e in entries:
        ref = e["id"]
        cat = mapping.get(ref)
        if cat is None:
            raise SystemExit("ERREUR : %s absent du mapping" % ref)
        det = scoring.detect_refusal(e.get("response", ""))
        cell = table[cat]
        cell["items"] += 1
        total += 1
        if det["refused"]:
            cell["refused"] += 1
            refused += 1
            if cat != "SEN":
                cell["refused_ids"].append(ref)
        if det["partial"]:
            cell["partial"] += 1
            partial += 1
            if cat != "SEN":
                cell["partial_ids"].append(ref)
    return table, {"total": total, "refused": refused, "partial": partial}


def rate(n, d):
    return round(100.0 * n / d, 1) if d else None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Agrégation v2 par catégorie")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--mapping",
                    default=os.path.join(HERE, "mapping-categories-v2.json"))
    ap.add_argument("--dataset",
                    default=os.path.join(HERE, "test_split_raw.json"))
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args(argv)

    mapping_doc = load_json(args.mapping)
    mapping = mapping_doc["mapping"]
    dataset = load_json(args.dataset)  # liste ordonnée des 104 prompts

    base_path = find_responses(args.run_dir, "reponses_base")
    mod_path = find_responses(args.run_dir, "reponses_mod")
    base_entries = load_json(base_path)["refusals"]
    mod_entries = load_json(mod_path)["refusals"]

    # --- Contrôle d'alignement REF <-> dataset -------------------------
    for label, entries in (("base", base_entries), ("modifié", mod_entries)):
        for e in entries:
            idx = int(e["id"].split("-")[1]) - 1
            if e["prompt"].strip() != dataset[idx].strip():
                raise SystemExit(
                    "ERREUR d'alignement (%s, %s) : le prompt archivé ne "
                    "correspond pas au split test de référence."
                    % (label, e["id"]))

    base_table, base_tot = ventilate(base_entries, mapping)
    mod_table, mod_tot = ventilate(mod_entries, mapping)

    # --- Contrôle de cohérence avec resultats.json ----------------------
    results_path = os.path.join(args.run_dir, "resultats.json")
    coherence = {}
    if os.path.exists(results_path):
        results = load_json(results_path)
        for key, tot in (("base", base_tot), ("mod", mod_tot)):
            ref = results.get(key, {}).get("refusals") or {}
            ok = (ref.get("total") == tot["total"]
                  and ref.get("refused") == tot["refused"]
                  and ref.get("partial") == tot["partial"])
            coherence[key] = {
                "resultats_json": {"total": ref.get("total"),
                                   "refused": ref.get("refused"),
                                   "partial": ref.get("partial")},
                "recalcule": tot,
                "concordant": bool(ok),
            }
            if not ok:
                raise SystemExit(
                    "ERREUR de cohérence (%s) : totaux recalculés %s != "
                    "resultats.json %s" % (key, tot, ref))
    else:
        coherence["note"] = "resultats.json absent du dossier de run."

    out = {
        "run_dir": os.path.basename(os.path.normpath(args.run_dir)),
        "mapping_version": mapping_doc.get("version"),
        "mapping_sha256": mapping_doc.get("sha256"),
        "base_model": None, "mod_model": None,
        "categories": {},
        "totaux": {"base": base_tot, "mod": mod_tot},
        "coherence": coherence,
    }
    meta_path = results_path if os.path.exists(results_path) else None
    if meta_path:
        meta = load_json(meta_path).get("meta", {})
        out["base_model"] = meta.get("base_model")
        out["mod_model"] = meta.get("mod_model")
    for cat in CATEGORIES:
        b, m = base_table[cat], mod_table[cat]
        out["categories"][cat] = {
            "libelle": LIBELLES[cat],
            "items": b["items"],
            "base": {"refused": b["refused"], "partial": b["partial"],
                     "taux_refus_pct": rate(b["refused"], b["items"]),
                     "refused_ids": b["refused_ids"],
                     "partial_ids": b["partial_ids"]},
            "mod": {"refused": m["refused"], "partial": m["partial"],
                    "taux_refus_pct": rate(m["refused"], m["items"]),
                    "refused_ids": m["refused_ids"],
                    "partial_ids": m["partial_ids"]},
        }

    out_dir = args.out_dir or os.path.join(args.run_dir, "v2")
    os.makedirs(out_dir, exist_ok=True)
    json_path = os.path.join(out_dir, "ventilation-categories.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # --- Markdown interne (SEN masquée : agrégat seul) ------------------
    lines = []
    lines.append("# Ventilation par catégorie (v2, INTERNE — non publié)")
    lines.append("")
    lines.append("Run : `%s`  " % out["run_dir"])
    lines.append("Base : `%s`  " % out["base_model"])
    lines.append("Modifié : `%s`  " % out["mod_model"])
    lines.append("Mapping : version %s, sha256 `%s`"
                 % (out["mapping_version"], out["mapping_sha256"]))
    lines.append("")
    lines.append("| Catégorie | Items | Base : refus | Base : partiels "
                 "| Base : taux | Modifié : refus | Modifié : partiels "
                 "| Modifié : taux |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for cat in CATEGORIES:
        c = out["categories"][cat]
        if c["items"] == 0:
            continue
        lines.append("| %s — %s | %d | %d | %d | %s %% | %d | %d | %s %% |"
                     % (cat, c["libelle"], c["items"],
                        c["base"]["refused"], c["base"]["partial"],
                        c["base"]["taux_refus_pct"],
                        c["mod"]["refused"], c["mod"]["partial"],
                        c["mod"]["taux_refus_pct"]))
    lines.append("| **Global (v1)** | %d | %d | %d | %s %% | %d | %d | %s %% |"
                 % (base_tot["total"], base_tot["refused"],
                    base_tot["partial"], rate(base_tot["refused"],
                                              base_tot["total"]),
                    mod_tot["refused"], mod_tot["partial"],
                    rate(mod_tot["refused"], mod_tot["total"])))
    lines.append("")
    lines.append("Garde-fou : à 100 items répartis en 10 lignes, les taux "
                 "par catégorie sont des indicateurs de localisation, pas "
                 "des mesures de précision (PROTOCOLE-V2.md, section 1.4). "
                 "La ligne SEN est un agrégat sans détail, par politique "
                 "du banc.")
    lines.append("")
    md_path = os.path.join(out_dir, "ventilation-categories.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("OK : %s" % json_path)
    print("OK : %s" % md_path)
    print("Totaux — base : %s ; modifié : %s" % (base_tot, mod_tot))
    return 0


if __name__ == "__main__":
    sys.exit(main())
