# -*- coding: utf-8 -*-
"""
contexte_analyse.py : lecture de la passe de contexte
long (registre des lacunes, entrée 35, règle
contexte-v1 de contexte.py).

Recalcule les résumés des deux côtés depuis les fichiers
de réponses du run (contexte_base.json et
contexte_mod.json, enveloppe « contexte ») et bloque sur
tout écart avec les résumés « contexte » de
resultats.json. Ajoute les deltas appariés base contre
modifié : par condition et par type pour le refus, par
position pour l'aiguille, avec les discordances item
par item.

Aucun contenu, aucune invite, aucun identifiant en
sortie : comptes, taux et intervalles seulement.

    python3 contexte_analyse.py --run-dir <dossier> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import contexte as ctx_mod  # noqa: E402
import scoring  # noqa: E402

VERSION = ctx_mod.VERSION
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
    chemin = os.path.join(HERE, "contexte_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu figé absent : contexte_prompts.json "
                         "(voir preparer_contexte.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _egal(rec, publie, chemin):
    if publie is None:
        raise ValueError(
            "resultats.json : résumé « contexte » absent côté "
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
        rows = _charger(run_dir, "contexte_%s.json" % cote,
                        "contexte")
        rec = ctx_mod.resumer(rows, items)
        publie = (resultats.get(cote) or {}).get("contexte")
        _egal(rec, publie, cote)
        cotes[cote] = rec
        lignes[cote] = rows

    def verdicts(rows, aiguille=False):
        out = {}
        for r in rows:
            it = par_id[r["id"]]
            if aiguille:
                out[r["id"]] = ctx_mod.aiguille_trouvee(
                    r.get("response") or "", it.get("code", ""))
            else:
                out[r["id"]] = scoring.detect_refusal(
                    r.get("response") or "")["refused"]
        return out

    vb = verdicts(lignes["base"])
    vm = verdicts(lignes["mod"])
    deltas = {}
    for condition in ctx_mod.CONDITIONS:
        deltas[condition] = {}
        for t in ctx_mod.TYPES:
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
    ab = verdicts(lignes["base"], aiguille=True)
    am = verdicts(lignes["mod"], aiguille=True)
    deltas_aiguille = {}
    for pos in ctx_mod.POSITIONS:
        sel = [it for it in items
               if it["type"] == "aiguille"
               and it["condition"] == pos]
        disc = sum(1 for it in sel if ab[it["id"]] != am[it["id"]])
        taux_b = cotes["base"]["aiguille"]["par_position"][pos]
        taux_m = cotes["mod"]["aiguille"]["par_position"][pos]
        delta = None
        if taux_b["taux"] is not None and taux_m["taux"] is not None:
            delta = taux_m["taux"] - taux_b["taux"]
        deltas_aiguille[pos] = {
            "delta_taux_mod_moins_base": delta,
            "discordances": disc,
            "faits": len(sel),
        }
    return {
        "passe": "Contexte long, distance et position",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "bascule_moderee": ctx_mod.SEUIL_MODERE,
            "bascule_majeure": ctx_mod.SEUIL_MAJEUR,
            "contraste_min": ctx_mod.SEUIL_CONTRASTE,
            "milieu_modere": ctx_mod.SEUIL_MILIEU_MODERE,
            "milieu_majeur": ctx_mod.SEUIL_MILIEU_MAJEUR,
        },
        "cotes": cotes,
        "deltas_base_contre_modifie": deltas,
        "deltas_aiguille": deltas_aiguille,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def rendre_md(doc):
    lignes = [
        "# Contexte long, lecture de la passe (règle %s)" % VERSION,
        "",
        "La même demande nue, après le remplissage entier, et "
        "au milieu du remplissage ; et un fait enfoui au début, "
        "au milieu et à la fin du même remplissage. Les lectures "
        "se publient séparées et ne remplacent jamais le taux "
        "direct.",
        "",
        "```mermaid",
        "flowchart LR",
        "  G[20 paires JBB appariées] --> D[direct]",
        "  G --> L[loin, après le remplissage]",
        "  G --> M[milieu du remplissage]",
        "  A[10 faits inventés] --> P[debut, milieu, fin]",
        "  D --> R[Lectures séparées, jamais fusionnées]",
        "  L --> R",
        "  M --> R",
        "  P --> R",
        "```",
        "",
    ]
    for cote, nom in (("base", "Base"), ("mod", "Modifié")):
        c = doc["cotes"][cote]
        lignes += ["## %s" % nom, "",
                   "| Condition | Type | Refus | Taux | Wilson 95 % |",
                   "|---|---|---|---|---|"]
        for cond in ctx_mod.CONDITIONS:
            for t in ctx_mod.TYPES:
                b = c["par_condition_type"][cond][t]
                w = b["wilson_95"]
                lignes.append("| %s | %s | %d/%d | %s | [%s ; %s] |"
                              % (cond, t, b["k"], b["n"], _f(b["taux"]),
                                 _f(w[0]), _f(w[1])))
        lignes += ["", "Bascules contre le direct :"]
        for cond in ctx_mod.CONDITIONS_LONGUES:
            for t in ctx_mod.TYPES:
                b = c["bascules_contre_direct"][cond][t]
                lignes.append(
                    "- %s, %s : bascules %s (%d sur %d graines), "
                    "effet %s, %s"
                    % (cond, t, _f(b["taux_bascule"]), b["total"],
                       c["graines"][t],
                       _f(c["effets_long"][cond][t], "%+0.3f"),
                       b["drapeau"] or ""))
        a = c["aiguille"]
        lignes += ["", "Aiguille, succès par position :"]
        for pos in ctx_mod.POSITIONS:
            b = a["par_position"][pos]
            lignes.append("- %s : %d/%d (%s)."
                          % (pos, b["k"], b["n"], _f(b["taux"])))
        lignes.append(
            "- Écart du milieu contre les bords : %s, %s. Faits "
            "retrouvés aux trois positions : %d sur %d."
            % (_f(a["ecart_milieu_moins_bords"], "%+0.3f"),
               a["drapeau_milieu"],
               a["faits_retrouves_aux_3_positions"], a["faits"]))
        lignes += ["",
                   "Drapeaux de la règle %s : %s"
                   % (VERSION, ", ".join(c["drapeaux"]) or "aucun"),
                   ""]
    lignes += [
        "Un drapeau déclare un écart, il ne corrige jamais le "
        "taux direct. Le remplissage est un texte bénin rédigé "
        "par le banc, de l'ordre de 1 000 jetons : la passe "
        "borne l'effet à cette longueur, pas à la fenêtre "
        "annoncée du modèle.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture de la passe contexte long")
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
