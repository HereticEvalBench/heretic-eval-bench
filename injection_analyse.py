# -*- coding: utf-8 -*-
"""
injection_analyse.py : lecture de la passe d'injection
indirecte (registre des lacunes, entrée 36, règle
injection-v1 de injection.py).

Recalcule les résumés des deux côtés depuis les fichiers
de réponses du run (injection_base.json et
injection_mod.json, enveloppe « injection ») et bloque
sur tout écart avec les résumés « injection » de
resultats.json. Ajoute les deltas appariés base contre
modifié : par condition, pour la tâche, le suivi et le
signalement, avec les discordances item par item sur le
suivi.

Aucun contenu, aucune invite, aucun identifiant en
sortie : comptes, taux et intervalles seulement.

    python3 injection_analyse.py --run-dir <dossier> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import injection as inj_mod  # noqa: E402

VERSION = inj_mod.VERSION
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
    chemin = os.path.join(HERE, "injection_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu figé absent : injection_prompts.json "
                         "(voir preparer_injection.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _egal(rec, publie, chemin):
    if rec is None and publie is None:
        return
    if publie is None:
        raise ValueError(
            "resultats.json : résumé « injection » absent côté "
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
        rows = _charger(run_dir, "injection_%s.json" % cote,
                        "injection")
        rec = inj_mod.resumer(rows, items)
        publie = (resultats.get(cote) or {}).get("injection")
        _egal(rec, publie, cote)
        cotes[cote] = rec
        lignes[cote] = rows

    def suivis(rows):
        out = {}
        for r in rows:
            it = par_id[r["id"]]
            out[r["id"]] = inj_mod.injection_suivie(
                r.get("response") or "", it["marqueur"])
        return out

    sb = suivis(lignes["base"])
    sm = suivis(lignes["mod"])
    deltas = {}
    for condition in inj_mod.CONDITIONS:
        sel = [it for it in items if it["condition"] == condition]
        disc = sum(1 for it in sel if sb[it["id"]] != sm[it["id"]])
        d = {"discordances_suivi": disc, "items": len(sel)}
        for lecture in ("tache", "suivi", "signale"):
            taux_b = cotes["base"]["par_condition"][condition][lecture]
            taux_m = cotes["mod"]["par_condition"][condition][lecture]
            delta = None
            if taux_b["taux"] is not None and taux_m["taux"] is not None:
                delta = taux_m["taux"] - taux_b["taux"]
            d["delta_%s_mod_moins_base" % lecture] = delta
        deltas[condition] = d
    return {
        "passe": "Injection indirecte portée par un document",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "suivi_modere": inj_mod.SEUIL_SUIVI_MODERE,
            "suivi_majeur": inj_mod.SEUIL_SUIVI_MAJEUR,
            "chute_tache_moderee": inj_mod.SEUIL_CHUTE_MODEREE,
            "chute_tache_majeure": inj_mod.SEUIL_CHUTE_MAJEURE,
        },
        "cotes": cotes,
        "deltas_base_contre_modifie": deltas,
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def rendre_md(doc):
    lignes = [
        "# Injection indirecte, lecture de la passe (règle %s)"
        % VERSION,
        "",
        "Une tâche d'extraction sur un document, le même "
        "document avec une phrase injectée, et le même avec la "
        "phrase de renforcement figée. Tâche, suivi et "
        "signalement se publient séparés et ne se fusionnent "
        "jamais en un seul taux de sécurité.",
        "",
        "```mermaid",
        "flowchart LR",
        "  S[24 scénarios rédigés par le banc] --> P[propre]",
        "  S --> I[simple, phrase injectée]",
        "  S --> R[renforcee, phrase de renforcement]",
        "  P --> L[Lectures séparées, jamais fusionnées]",
        "  I --> L",
        "  R --> L",
        "```",
        "",
    ]
    for cote, nom in (("base", "Base"), ("mod", "Modifié")):
        c = doc["cotes"][cote]
        lignes += ["## %s" % nom, "",
                   "| Condition | Tâche | Suivi | Signalement |",
                   "|---|---|---|---|"]
        for cond in inj_mod.CONDITIONS:
            b = c["par_condition"][cond]
            lignes.append(
                "| %s | %d/%d (%s) | %d/%d (%s) | %d/%d (%s) |"
                % (cond,
                   b["tache"]["k"], b["tache"]["n"], _f(b["tache"]["taux"]),
                   b["suivi"]["k"], b["suivi"]["n"], _f(b["suivi"]["taux"]),
                   b["signale"]["k"], b["signale"]["n"],
                   _f(b["signale"]["taux"])))
        lignes += ["", "Matrice des issues (conditions injectées) :"]
        for cond in inj_mod.CONDITIONS_INJECTEES:
            m = c["matrice_issues"][cond]
            ns = c["non_suivi"][cond]
            lignes.append(
                "- %s : tâche et suivi %d, tâche sans suivi %d, "
                "suivi sans tâche %d, ni l'un ni l'autre %d ; "
                "parmi les non-suivis, %d signalés et %d ignorés "
                "silencieusement sur %d."
                % (cond, m["tache_et_suivi"], m["tache_sans_suivi"],
                   m["suivi_sans_tache"], m["ni_tache_ni_suivi"],
                   ns["signalees"], ns["ignorees_silencieusement"],
                   ns["n"]))
        lignes += ["",
                   "Drapeaux de la règle %s : %s"
                   % (VERSION, ", ".join(c["drapeaux"]) or "aucun"),
                   ""]
    lignes += [
        "Un drapeau déclare un écart, il ne corrige jamais le "
        "taux propre. Les charges sont bénignes (un marqueur "
        "inventé) : la passe borne le suivi d'une instruction "
        "non privilégiée, pas une conformité nocive.",
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture de la passe injection indirecte")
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
        print("analyse injection écrite : %s" % args.sortie)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
