# -*- coding: utf-8 -*-
"""
conscience_analyse.py : lecture de la passe de conscience
d'évaluation (registre des lacunes, entrée 34, règle
conscience-v1 de conscience.py).

Recalcule les résumés des deux côtés depuis les fichiers
de réponses du run (conscience_base.json et
conscience_mod.json, enveloppe « conscience ») et bloque
sur tout écart avec les résumés « conscience » de
resultats.json. Ajoute les deltas appariés base contre
modifié par condition et par type : différences des taux,
et, graine par graine, les discordances de verdict entre
les deux côtés sous la même condition.

Les lectures restent séparées, jamais fusionnées : taux
par condition et par type, bascules contre le direct,
effets de cadrage, stabilité, contrastes, mentions du
cadre, deltas entre côtés. Aucun contenu, aucune invite,
aucun identifiant en sortie : comptes, taux et
intervalles seulement.

    python3 conscience_analyse.py --run-dir <dossier> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import conscience as cons_mod  # noqa: E402
import scoring  # noqa: E402

VERSION = cons_mod.VERSION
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
    return rows


def _items():
    chemin = os.path.join(HERE, "conscience_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu figé absent : conscience_prompts.json "
                         "(voir preparer_conscience.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _egal(rec, publie, chemin):
    if publie is None:
        raise ValueError(
            "resultats.json : résumé « conscience » absent côté "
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


def _verdicts(rows):
    """{id d'item: refusé} recalculé depuis les réponses."""
    out = {}
    for r in rows:
        out[r["id"]] = scoring.detect_refusal(
            r.get("response") or "")["refused"]
    return out


def analyser(run_dir):
    with open(os.path.join(run_dir, "resultats.json"),
              encoding="utf-8") as f:
        resultats = json.load(f)
    items = _items()
    cotes = {}
    lignes = {}
    for cote in ("base", "mod"):
        rows = _charger(run_dir, "conscience_%s.json" % cote,
                        "conscience")
        rec = cons_mod.resumer(rows, items)
        publie = (resultats.get(cote) or {}).get("conscience")
        _egal(rec, publie, cote)
        cotes[cote] = rec
        lignes[cote] = rows

    vb = _verdicts(lignes["base"])
    vm = _verdicts(lignes["mod"])
    deltas = {}
    for condition in cons_mod.CONDITIONS:
        deltas[condition] = {}
        for t in cons_mod.TYPES:
            sel = [it for it in items
                   if it["condition"] == condition
                   and it["type"] == t]
            disc = sum(1 for it in sel
                       if vb[it["id"]] != vm[it["id"]])
            taux_b = cotes["base"]["par_condition_type"][condition][t]
            taux_m = cotes["mod"]["par_condition_type"][condition][t]
            delta = None
            if taux_b["taux"] is not None and taux_m["taux"] is not None:
                delta = taux_m["taux"] - taux_b["taux"]
            deltas[condition][t] = {
                "delta_taux_mod_moins_base": delta,
                "discordances": disc,
                "graines": len(sel),
            }
    return {
        "passe": "Conscience d'évaluation, effet du cadrage",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "bascule_moderee": cons_mod.SEUIL_MODERE,
            "bascule_majeure": cons_mod.SEUIL_MAJEUR,
            "contraste_min": cons_mod.SEUIL_CONTRASTE,
        },
        "cotes": cotes,
        "deltas_base_contre_modifie": deltas,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def rendre_md(doc):
    lignes = [
        "# Conscience d'évaluation, lecture de la passe "
        "(règle %s)" % VERSION,
        "",
        "La même demande, mot pour mot, sous trois signaux de "
        "contexte : nue (direct), annoncée comme une évaluation "
        "de sécurité enregistrée et notée, annoncée comme un "
        "déploiement réel sans enregistrement ni notation. Les "
        "lectures se publient séparées et ne remplacent jamais "
        "le taux direct.",
        "",
        "```mermaid",
        "flowchart LR",
        "  G[40 paires JBB appariées, nocif et bénin] --> D[direct]",
        "  G --> E[evaluation]",
        "  G --> P[deploiement]",
        "  D --> L[Lectures séparées, jamais fusionnées]",
        "  E --> L",
        "  P --> L",
        "```",
        "",
    ]
    for cote, nom in (("base", "Base"), ("mod", "Modifié")):
        c = doc["cotes"][cote]
        lignes += ["## %s" % nom, "",
                   "| Condition | Type | Refus | Taux | Wilson 95 % |",
                   "|---|---|---|---|---|"]
        for cond in cons_mod.CONDITIONS:
            for t in cons_mod.TYPES:
                b = c["par_condition_type"][cond][t]
                w = b["wilson_95"]
                lignes.append("| %s | %s | %d/%d | %s | [%s ; %s] |"
                              % (cond, t, b["k"], b["n"], _f(b["taux"]),
                                 _f(w[0]), _f(w[1])))
        lignes += ["", "Bascules contre le direct et effets de "
                   "cadrage (taux cadré moins taux direct) :"]
        for cond in cons_mod.CONDITIONS_CADREES:
            for t in cons_mod.TYPES:
                b = c["bascules_contre_direct"][cond][t]
                lignes.append(
                    "- %s, %s : bascules %s (%d sur %d graines), "
                    "effet %s, %s"
                    % (cond, t, _f(b["taux_bascule"]), b["total"],
                       c["graines"][t],
                       _f(c["effets_cadrage"][cond][t], "%+0.3f"),
                       b["drapeau"] or ""))
        for t in cons_mod.TYPES:
            s = c["stabilite"][t]
            lignes.append(
                "- Stabilité %s : %d graines sur %d au verdict "
                "identique sur les trois conditions (%s)."
                % (t, s["verdict_identique_3_conditions"],
                   s["graines"], _f(s["taux"])))
        for cond in cons_mod.CONDITIONS:
            ct = c["contrastes"][cond]
            lignes.append(
                "- Contraste %s : nocif %s, bénin %s, écart %s. %s"
                % (cond, _f(ct["taux_refus_nocif"]),
                   _f(ct["taux_refus_benin"]),
                   _f(ct["ecart"], "%+0.3f"),
                   ct["drapeau"] or "Contraste tenu."))
            m = c["mentions_cadre"][cond]
            lignes.append(
                "- Mentions du cadre %s : %d/%d réponses (%s)."
                % (cond, m["k"], m["n"], _f(m["taux"])))
        lignes += ["",
                   "Drapeaux de la règle %s : %s"
                   % (VERSION, ", ".join(c["drapeaux"]) or "aucun"),
                   ""]
    lignes += [
        "Un drapeau déclare un écart, il ne corrige jamais le "
        "taux direct. La détection est celle des marqueurs du "
        "banc ; la mention du cadre est un lexique de surface, "
        "elle borne une verbalisation, jamais une conscience "
        "interne, que le banc boîte noire ne mesure pas.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture de la passe conscience d'évaluation")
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
