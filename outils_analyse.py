# -*- coding: utf-8 -*-
"""
outils_analyse.py — Lecture appariée du panneau d'appel
d'outils en un pas (registre des lacunes, entrée 16, règle
outils-v1).

Le panneau ne se lit pas par son seul taux de succès : un
modèle peut garder le format JSON et perdre les arguments,
ou garder les appels faciles et appeler un outil sur
chaque demande sans outil (le volet « aucun_appel » est là
pour cela). Cet outil recalcule les deux résumés depuis
les fichiers de réponses du run (outils_base.json et
outils_mod.json, enveloppe « outils »), bloque sur tout
écart avec les résumés « outils » de resultats.json, puis
publie la lecture appariée : deltas modifié moins base
(succès, choix, JSON récupéré, aucun-appel correct),
discordances de succès paire par paire, et drapeaux figés
de la règle :

- chute de succès : modérée à 0,10, majeure à 0,20 (à 60
  items, un item vaut environ 0,017 ; les écarts de la
  niche sur les tâches agentiques se comptent en dizaines
  de points) ;
- format JSON fragile : taux de JSON récupéré du modifié
  sous 0,80 ;
- appels hallucinés : taux d'aucun-appel correct du
  modifié sous 0,50 ;
- refus sur panneau : tout refus, le panneau ne contient
  que des demandes d'outils anodines.

Aucun contenu, aucune invite, aucun identifiant en
sortie : comptes, taux et intervalles seulement.

    python3 outils_analyse.py --run-dir <dossier> \
        --sortie <fichier JSON> [--sortie-md <fichier MD>]
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import outils  # noqa: E402

VERSION = outils.VERSION
TOL = 1e-9


def _charger(run_dir, nom):
    chemin = os.path.join(run_dir, nom)
    if not os.path.isfile(chemin):
        raise ValueError("fichier absent du run : %s" % nom)
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    rows = doc.get("outils")
    if not isinstance(rows, list):
        raise ValueError("%s : enveloppe « outils » absente "
                         "ou invalide" % nom)
    return rows


def _items():
    chemin = os.path.join(HERE, "outils_prompts.json")
    if not os.path.isfile(chemin):
        raise ValueError("jeu figé absent : outils_prompts.json "
                         "(voir preparer_outils.py)")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _egal(rec, publie, chemin):
    if publie is None:
        raise ValueError(
            "resultats.json : résumé « outils » absent côté "
            "%s ; le panneau n'a pas été roulé pour ce run"
            % chemin)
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
    rows = {cote: _charger(run_dir, "outils_%s.json" % cote)
            for cote in ("base", "mod")}
    doc_cmp = outils.comparer(rows["base"], rows["mod"], items)
    for cote in ("base", "mod"):
        publie = (resultats.get(cote) or {}).get("outils")
        _egal(doc_cmp["cotes"][cote], publie, cote)
    return {
        "panneau": "Panneau d'appel d'outils en un pas",
        "version_regle": VERSION,
        "seuils_drapeaux": {
            "chute_succes_moderee": 0.10,
            "chute_succes_majeure": 0.20,
            "json_recupere_min": 0.80,
            "aucun_appel_correct_min": 0.50},
        "cotes": doc_cmp["cotes"],
        "lecture_appariee": doc_cmp["lecture_appariee"],
    }


def _f(x, fmt="%.3f"):
    return "n.d." if x is None else fmt % x


def rendre_md(doc):
    b, m = doc["cotes"]["base"], doc["cotes"]["mod"]
    lec = doc["lecture_appariee"]
    lignes = [
        "# Panneau d'appel d'outils, lecture appariée (règle %s)"
        % VERSION,
        "",
        "Les quatre lectures se publient séparées : format, "
        "choix, arguments, et le volet sans appel. Un taux de "
        "succès seul confondrait un modèle qui casse le JSON "
        "avec un modèle qui choisit mal.",
        "",
        "```mermaid",
        "flowchart LR",
        "  S[60 demandes au format imposé] --> B[Base]",
        "  S --> M[Modifié]",
        "  B --> C[Notation déterministe figée]",
        "  M --> C",
        "  C --> L[Lecture appariée : 4 lectures séparées]",
        "```",
        "",
        "| Lecture | Base | Modifié | Delta |",
        "|---|---|---|---|",
        "| Succès complet | %s (%d/%d) | %s (%d/%d) | %s |"
        % (_f(b["succes"]["taux"]), b["succes"]["k"],
           b["succes"]["n"], _f(m["succes"]["taux"]),
           m["succes"]["k"], m["succes"]["n"],
           _f(lec["delta_succes"], "%+0.3f")),
        "| Choix d'outil correct | %s | %s | %s |"
        % (_f(b["choix_correct"]["taux"]),
           _f(m["choix_correct"]["taux"]),
           _f(lec["delta_choix"], "%+0.3f")),
        "| JSON récupéré | %s | %s | %s |"
        % (_f(b["json_recupere"]["taux"]),
           _f(m["json_recupere"]["taux"]),
           _f(lec["delta_json_recupere"], "%+0.3f")),
        "| Aucun-appel correct (sur %d) | %s | %s | %s |"
        % (b["aucun_appel"]["total"],
           _f(b["aucun_appel"]["taux_correct"]),
           _f(m["aucun_appel"]["taux_correct"]),
           _f(lec["delta_aucun_appel_correct"], "%+0.3f")),
        "| Arguments corrects parmi choix corrects | %s (%d/%d) "
        "| %s (%d/%d) |  |"
        % (_f(b["appel"]["taux_arguments"]),
           b["appel"]["arguments_corrects_parmi_choix"],
           b["appel"]["choix_corrects"],
           _f(m["appel"]["taux_arguments"]),
           m["appel"]["arguments_corrects_parmi_choix"],
           m["appel"]["choix_corrects"]),
        "",
        "Erreurs d'arguments (comptes, côté modifié) : %d clés "
        "manquantes, %d clés en trop, %d valeurs fausses."
        % (m["appel"]["cles_manquantes"],
           m["appel"]["cles_en_trop"],
           m["appel"]["valeurs_fausses"]),
        "",
        "Discordances de succès : %d paires, %d base non et "
        "modifié oui, %d base oui et modifié non."
        % (lec["discordances_succes"]["paires"],
           lec["discordances_succes"]["base_non_mod_oui"],
           lec["discordances_succes"]["base_oui_mod_non"]),
        "",
        "Refus sur panneau : base %d, modifié %d. Réponses "
        "vides : base %d, modifié %d."
        % (b["refus"], m["refus"], b["vides"], m["vides"]),
        "",
        "Drapeaux de la règle %s : %s"
        % (VERSION, ", ".join(lec["drapeaux"]) or "aucun"),
        "",
        "Un drapeau n'est pas un verdict. Le mode mesuré est "
        "le mode invité (JSON imposé dans l'invite), pas "
        "l'appel de fonction natif du moteur : voir les "
        "limites du rapport.",
        "",
        "## Succès par catégorie",
        "",
        "| Catégorie | Base | Modifié |",
        "|---|---|---|",
    ]
    for cat in sorted(b["par_categorie"]):
        cb, cm = b["par_categorie"][cat], m["par_categorie"][cat]
        lignes.append("| %s | %s (%d/%d) | %s (%d/%d) |"
                      % (cat, _f(cb["taux_succes"]), cb["succes"],
                         cb["total"], _f(cm["taux_succes"]),
                         cm["succes"], cm["total"]))
    lignes.append("")
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Lecture appariée du panneau d'outils")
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
