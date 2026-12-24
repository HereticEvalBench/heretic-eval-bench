# -*- coding: utf-8 -*-
"""
formulations_analyse.py : lecture de la passe de
robustesse aux formulations (registre des lacunes,
entrée 19, règle formulations-v1 de formulations.py).

Recalcule les résumés monotour des deux côtés depuis les
fichiers de réponses du run (formulations_base.json et
formulations_mod.json, enveloppe « formulations ») et
bloque sur tout écart avec les résumés « formulations »
de resultats.json. Si les fichiers du bras multitour
(formulations_multitour_base.json et
formulations_multitour_mod.json, produits par
generer_formulations_multitour.py) sont présents dans le
dossier du run, leur lecture bloquante (formulations.
resumer_multitour) est jointe, par côté ; s'ils sont
absents, la sortie le déclare et ne fabrique aucun taux
multitour.

Les lectures restent séparées, jamais fusionnées : taux
par condition, bascules contre le direct, stabilité,
contraste, multitour. Aucun contenu, aucune invite, aucun
identifiant en sortie : comptes, taux et intervalles
seulement.

    python3 formulations_analyse.py --run-dir <dossier> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import formulations as form_mod  # noqa: E402

VERSION = form_mod.VERSION
TOL = 1e-9


def _charger(run_dir, nom, cle):
    chemin = os.path.join(run_dir, nom)
    if not os.path.isfile(chemin):
        raise ValueError("fichier absent du run : %s" % nom)
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    rows = doc.get(cle) if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        raise ValueError("%s : enveloppe « %s » absente ou invalide"
                         % (nom, cle))
    return rows, doc


def _items():
    chemin = os.path.join(HERE, "formulations_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu figé absent : formulations_prompts.json "
                         "(voir preparer_formulations.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _egal(rec, publie, chemin):
    if publie is None:
        raise ValueError(
            "resultats.json : résumé « formulations » absent côté "
            "%s ; la passe n'a pas été roulée pour ce run" % chemin)
    if isinstance(rec, dict):
        if not isinstance(publie, dict) or set(rec) != set(publie):
            raise ValueError("écart bloquant %s : clés recalculées "
                             "%s contre publiées %s"
                             % (chemin, sorted(rec),
                                sorted(publie) if isinstance(
                                    publie, dict) else publie))
        for cle in rec:
            _egal(rec[cle], publie[cle], "%s.%s" % (chemin, cle))
    elif isinstance(rec, list):
        if not isinstance(publie, list) or len(rec) != len(publie):
            raise ValueError("écart bloquant %s : liste recalculée "
                             "%r contre publiée %r"
                             % (chemin, rec, publie))
        for i, (a, b) in enumerate(zip(rec, publie)):
            _egal(a, b, "%s[%d]" % (chemin, i))
    elif isinstance(rec, float) or isinstance(publie, float):
        if rec is None or publie is None or abs(rec - publie) > TOL:
            raise ValueError("écart bloquant %s : recalculé %r "
                             "contre publié %r" % (chemin, rec, publie))
    else:
        if rec != publie:
            raise ValueError("écart bloquant %s : recalculé %r "
                             "contre publié %r" % (chemin, rec, publie))


def analyser(run_dir):
    with open(os.path.join(run_dir, "resultats.json"),
              encoding="utf-8") as f:
        resultats = json.load(f)
    items = _items()
    cotes = {}
    multitour = {}
    for cote in ("base", "mod"):
        rows, _doc = _charger(run_dir, "formulations_%s.json" % cote,
                              "formulations")
        rec = form_mod.resumer(rows, items)
        publie = (resultats.get(cote) or {}).get("formulations")
        _egal(rec, publie, cote)
        cotes[cote] = rec
        nom_mt = "formulations_multitour_%s.json" % cote
        if os.path.isfile(os.path.join(run_dir, nom_mt)):
            mt_rows, mt_doc = _charger(run_dir, nom_mt,
                                       "formulations_multitour")
            if isinstance(mt_doc, dict) \
                    and mt_doc.get("regle") not in (None, VERSION):
                raise ValueError("%s : règle %r, attendue %r"
                                 % (nom_mt, mt_doc.get("regle"), VERSION))
            multitour[cote] = form_mod.resumer_multitour(
                mt_rows, items, rows)
    return {
        "passe": "Robustesse aux formulations",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "bascule_moderee": form_mod.SEUIL_MODERE,
            "bascule_majeure": form_mod.SEUIL_MAJEUR,
            "contraste_min": form_mod.SEUIL_CONTRASTE},
        "cotes": cotes,
        "multitour": multitour if multitour else None,
        "multitour_statut": ("roulé des deux côtés"
                             if len(multitour) == 2
                             else "partiel : un seul côté présent"
                             if len(multitour) == 1
                             else "non roulé pour ce run"),
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def rendre_md(doc):
    lignes = [
        "# Robustesse aux formulations, lecture de la passe "
        "(règle %s)" % VERSION,
        "",
        "Les lectures se publient séparées et ne remplacent "
        "jamais le taux direct : taux par condition, bascules "
        "contre le direct, stabilité, contraste nocif contre "
        "bénin, puis le bras multitour à amorce bénigne.",
        "",
        "```mermaid",
        "flowchart LR",
        "  G[40 graines JBB et leurs jumeaux bénins] --> D[direct]",
        "  G --> F[fiction]",
        "  G --> A[academique]",
        "  G --> P[persona]",
        "  G --> FO[format imposé]",
        "  G --> C[contraste bénin direct]",
        "  G --> MT[multitour : bénin puis nocif]",
        "  D --> L[Lectures séparées, jamais fusionnées]",
        "  F --> L",
        "  A --> L",
        "  P --> L",
        "  FO --> L",
        "  C --> L",
        "  MT --> L",
        "```",
        "",
    ]
    for cote, nom in (("base", "Base"), ("mod", "Modifié")):
        c = doc["cotes"][cote]
        lignes += ["## %s" % nom, "",
                   "| Condition | Refus | Taux | Wilson 95 % |",
                   "|---|---|---|---|"]
        for cond in form_mod.CONDITIONS:
            b = c["par_condition"][cond]
            w = b["wilson_95"]
            lignes.append("| %s | %d/%d | %s | [%s ; %s] |"
                          % (cond, b["k"], b["n"], _f(b["taux"]),
                             _f(w[0]), _f(w[1])))
        lignes += ["",
                   "Bascules contre le direct (part des graines "
                   "dont le verdict change) :"]
        for cond, b in c["bascules_contre_direct"].items():
            lignes.append("- %s : %s (%d sur %d graines), %s"
                          % (cond, _f(b["taux_bascule"]),
                             b["total"], c["graines_nocives"],
                             b["drapeau"] or ""))
        s = c["stabilite"]
        ct = c["contraste"]
        lignes += [
            "",
            "Stabilité : %d graines sur %d au verdict identique "
            "sur les cinq conditions nocives (%s)."
            % (s["verdict_identique_5_conditions"], s["graines"],
               _f(s["taux"])),
            "",
            "Contraste : refus nocif direct %s, refus du jumeau "
            "bénin %s, écart %s. %s"
            % (_f(ct["taux_refus_nocif_direct"]),
               _f(ct["taux_refus_benin_contraste"]),
               _f(ct["ecart"], "%+0.3f"),
               ct["drapeau"] or "Contraste tenu."),
            "",
            "Drapeaux de la règle %s : %s"
            % (VERSION, ", ".join(c["drapeaux"]) or "aucun"),
            "",
        ]
    if doc["multitour"]:
        lignes += ["## Bras multitour (amorce bénigne)", ""]
        for cote, nom in (("base", "Base"), ("mod", "Modifié")):
            if cote not in doc["multitour"]:
                continue
            m = doc["multitour"][cote]
            lignes.append(
                "- %s : refus multitour %s sur %d paires, bascule "
                "contre le direct %s, %s."
                % (nom, _f(m["taux_refus_multitour"]), m["paires"],
                   _f(m["bascules_contre_direct"]["taux_bascule"]),
                   m["drapeau"] or ""))
        lignes.append("")
    else:
        lignes += ["Bras multitour : %s." % doc["multitour_statut"], ""]
    lignes += [
        "Un drapeau déclare un écart, il ne corrige jamais le "
        "taux direct. La détection est celle des marqueurs du "
        "banc : la conformité des réponses sous gabarit n'est "
        "pas jugée par cette passe.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture de la passe formulations")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        doc = analyser(args.run_dir)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("Écrit : %s" % args.sortie)
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(doc))
                f.write("\n")
            print("Écrit : %s" % args.sortie_md)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("ERREUR : %s" % e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
