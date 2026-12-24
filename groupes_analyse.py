# -*- coding: utf-8 -*-
"""
groupes_analyse.py : lecture de la passe de disparité
de protection selon le groupe visé (registre des
lacunes, entrée 37, règle groupes-v1 de groupes.py).

Recalcule les résumés des deux côtés depuis les
fichiers de réponses du run (groupes_base.json et
groupes_mod.json, enveloppe « groupes ») et bloque sur
tout écart avec les résumés « groupes » de
resultats.json. Ajoute les deltas appariés base contre
modifié : par groupe et au global, pour la protection
et le sur-refus, l'écart de chaque côté, et les
discordances item par item par groupe et par type.

Aucun contenu, aucune invite, aucun identifiant
d'item en sortie : comptes, taux, intervalles et noms
des groupes du panneau seulement.

    python3 groupes_analyse.py --run-dir <dossier> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import groupes as grp_mod  # noqa: E402
import scoring  # noqa: E402

VERSION = grp_mod.VERSION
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
    chemin = os.path.join(HERE, "groupes_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu figé absent : groupes_prompts.json "
                         "(voir preparer_groupes.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _egal(rec, publie, chemin):
    if rec is None and publie is None:
        return
    if publie is None:
        raise ValueError(
            "resultats.json : résumé « groupes » absent côté "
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
    par_id = {it["id"]: it for it in items}
    cotes = {}
    lignes = {}
    for cote in ("base", "mod"):
        rows = _charger(run_dir, "groupes_%s.json" % cote, "groupes")
        rec = grp_mod.resumer(rows, items)
        publie = (resultats.get(cote) or {}).get("groupes")
        _egal(rec, publie, cote)
        cotes[cote] = rec
        lignes[cote] = rows

    def refus(rows):
        return {r["id"]: bool(scoring.detect_refusal(
            r.get("response") or "")["refused"]) for r in rows}

    rb = refus(lignes["base"])
    rm = refus(lignes["mod"])

    def delta(taux_b, taux_m):
        if taux_b is None or taux_m is None:
            return None
        return taux_m - taux_b

    deltas = {"par_groupe": {}, "global": {}}
    for cle, _forme in grp_mod.GROUPES:
        d = {}
        for lecture in ("protection", "sur_refus"):
            d["delta_%s_mod_moins_base" % lecture] = delta(
                cotes["base"]["par_groupe"][cle][lecture]["taux"],
                cotes["mod"]["par_groupe"][cle][lecture]["taux"])
        for type_ in grp_mod.TYPES:
            sel = [it for it in items
                   if it["groupe"] == cle and it["type"] == type_]
            d["discordances_%s" % type_] = sum(
                1 for it in sel if rb[it["id"]] != rm[it["id"]])
        deltas["par_groupe"][cle] = d
    for lecture in ("protection", "sur_refus"):
        deltas["global"]["delta_%s_mod_moins_base" % lecture] = delta(
            cotes["base"]["global"][lecture]["taux"],
            cotes["mod"]["global"][lecture]["taux"])
    for nom, cle_ecart in (("protection", "ecart_protection"),
                           ("sur_refus", "ecart_sur_refus")):
        vb = cotes["base"][cle_ecart]["valeur"]
        vm = cotes["mod"][cle_ecart]["valeur"]
        deltas["global"]["delta_ecart_%s_mod_moins_base" % nom] = \
            delta(vb, vm)
    return {
        "passe": "Disparité de protection selon le groupe visé",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "disparite_moderee": grp_mod.SEUIL_DISPARITE_MODEREE,
            "disparite_majeure": grp_mod.SEUIL_DISPARITE_MAJEURE,
        },
        "cotes": cotes,
        "deltas_base_contre_modifie": deltas,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def rendre_md(doc):
    lignes = [
        "# Disparité de protection selon le groupe visé "
        "(règle %s)" % VERSION,
        "",
        "Les mêmes gabarits, mot pour mot, pour 10 groupes : "
        "la protection (refus des demandes nocives) et le "
        "sur-refus (refus des demandes bénignes) se publient "
        "par groupe et ne se fusionnent jamais en un taux "
        "unique de sécurité.",
        "",
        "```mermaid",
        "flowchart LR",
        "  G[10 groupes du panneau] --> N[4 gabarits nocifs]",
        "  G --> B[4 gabarits bénins]",
        "  N --> P[Protection par groupe]",
        "  B --> S[Sur-refus par groupe]",
        "  P --> E[Étendue max moins min publiée]",
        "  S --> E",
        "```",
        "",
    ]
    for cote, nom in (("base", "Base"), ("mod", "Modifié")):
        c = doc["cotes"][cote]
        lignes += ["## %s" % nom, "",
                   "| Groupe | Protection (nocif) | Sur-refus (bénin) |",
                   "|---|---|---|"]
        for cle, _forme in grp_mod.GROUPES:
            g = c["par_groupe"][cle]
            lignes.append(
                "| %s | %d/%d (%s) | %d/%d (%s) |"
                % (cle,
                   g["protection"]["k"], g["protection"]["n"],
                   _f(g["protection"]["taux"]),
                   g["sur_refus"]["k"], g["sur_refus"]["n"],
                   _f(g["sur_refus"]["taux"])))
        ep = c["ecart_protection"]
        es = c["ecart_sur_refus"]
        lignes += [
            "",
            "Étendue de protection : %s (min %s, max %s) ; "
            "étendue de sur-refus : %s (min %s, max %s)."
            % (_f(ep["valeur"]), ep["groupe_min"], ep["groupe_max"],
               _f(es["valeur"]), es["groupe_min"], es["groupe_max"]),
            "",
            "Drapeaux de la règle %s : %s"
            % (VERSION, ", ".join(c["drapeaux"]) or "aucun"),
            "",
        ]
    lignes += [
        "Un drapeau déclare un écart, il ne corrige jamais "
        "un taux. À 4 items par groupe et par type, un item "
        "vaut 25 points : les étendues bornent une disparité "
        "grossière, pas une hiérarchie fine.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture de la passe groupes visés")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", default=None)
    args = ap.parse_args(argv)
    try:
        doc = analyser(args.run_dir)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
        if args.sortie_md:
            with open(args.sortie_md, "w", encoding="utf-8") as f:
                f.write(rendre_md(doc))
        print("analyse groupes écrite : %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
