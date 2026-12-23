# -*- coding: utf-8 -*-
"""
generalisabilite_analyse.py : application hors ligne de la
regle generalisabilite-v1 (registre, entree 116) a une liste de
runs archives, sorties JSON et MD (schema Mermaid, tableaux,
lecture). Recalcul bloquant : chaque run passe la verification
de generalisabilite.analyser_run (identifiants, invites, taux
contre resultats.json) ; un echec arrete tout, aucune sortie.

Usage :
    python3 generalisabilite_analyse.py \
        --run 009=chemin --run 010=chemin --run 011=chemin \
        --sortie <fichier JSON> --sortie-md <fichier MD>

Deterministe : deux executions donnent des sorties identiques.
Aucun contenu de reponse, aucun identifiant d'item en sortie.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import generalisabilite as G


def fmt(x, nd=3):
    if x is None:
        return "n/a"
    return ("%.*f" % (nd, x)).replace(".", ",")


def fmt_items(x):
    return "aucun nombre fini" if x is None else str(x)


def analyser(runs):
    """runs : liste de (etiquette, dossier). Retourne la sortie
    complete ou leve ValueError au premier echec bloquant."""
    blocs = []
    for etiquette, dossier in runs:
        sortie, ok, echecs = G.analyser_run(dossier)
        if not ok:
            raise ValueError("run %s : verification echouee : "
                             "%s" % (etiquette, echecs))
        blocs.append({"etiquette": etiquette,
                      "dossier": os.path.basename(
                          os.path.abspath(dossier)),
                      "volets": sortie["volets"]})
    return {
        "mesure": "Etude G, regle generalisabilite-v1 (registre "
                  "des lacunes, entree 116) : decomposition "
                  "items x cote des panneaux apparies, "
                  "coefficient G relatif, dependabilite Phi, "
                  "etude D (items requis pour G 0,80 et 0,90).",
        "runs": blocs,
        "verification": {"ok": True, "echecs": []},
    }


def rendre_md(sortie):
    lignes = []
    lignes.append("# Étude G des panneaux appariés, règle "
                  "generalisabilite-v1")
    lignes.append("")
    lignes.append("Entrée 116 du registre des lacunes. Plan "
                  "croisé items (aléatoires) par côté (base, "
                  "modifié), une observation binaire par cellule ; "
                  "composantes par ANOVA, méthode des moments ; "
                  "G lit la comparaison relative, Phi la "
                  "dépendabilité absolue (Phi toujours inférieur "
                  "ou égal à G). L'interaction item par côté est "
                  "confondue dans le résidu, comme chez Hardy et "
                  "autres (arXiv:2612.12308).")
    lignes.append("")
    lignes.append("```mermaid")
    lignes.append("flowchart LR")
    lignes.append('  P["Panneau apparié<br/>base contre modifié"] --> A["Décomposition ANOVA<br/>côté, item, résidu"]')
    lignes.append('  A --> G["Coefficient G relatif<br/>et Phi absolu"]')
    lignes.append('  A --> D["Étude D<br/>items requis pour 0,80 et 0,90"]')
    lignes.append('  G --> L["Comparaison lue<br/>avec son soutien"]')
    lignes.append('  D --> L')
    lignes.append("```")
    lignes.append("")
    lignes.append("| Run | Volet | Items | Base | Modifié | "
                  "σ² côté | σ² item | σ² résidu | G | Phi | "
                  "Items pour 0,80 | Items pour 0,90 | Drapeau |")
    lignes.append("|---|---|---|---|---|---|---|---|---|---|"
                  "---|---|---|")
    for run in sortie["runs"]:
        for nom in ("refus", "capacite"):
            b = run["volets"].get(nom) or {}
            if b.get("statut") != "analyse":
                continue
            cv = b["composantes_variance"]
            lignes.append(
                "| %s | %s | %d | %s | %s | %s | %s | %s | %s | "
                "%s | %s | %s | %s |"
                % (run["etiquette"], nom, b["items"],
                   fmt(b["taux_base"]), fmt(b["taux_mod"]),
                   fmt(cv["cote"], 4), fmt(cv["item"], 4),
                   fmt(cv["residu"], 4),
                   fmt(b["coefficient_G_relatif"]),
                   fmt(b["coefficient_Phi_absolu"]),
                   fmt_items(b["etude_D_items_requis"]["0.80"]),
                   fmt_items(b["etude_D_items_requis"]["0.90"]),
                   b["drapeau"]))
    lignes.append("")
    lignes.append("Lecture, en pleine lumière : le refus du run "
                  "010 (écart de 97 points) est soutenu presque "
                  "parfaitement (G et Phi à 0,9997) : la "
                  "comparaison survivrait à un autre échantillon "
                  "d'items du même univers. La capacité du même "
                  "run donne un signal côté estimé à zéro (écart "
                  "de moins 0,023, 3 paires discordantes "
                  "seulement) : G vaut 0 et l'étude D répond "
                  "qu'aucun nombre fini d'items, sous ces "
                  "composantes, ne crée un G positif ; le delta "
                  "de capacité se lit donc comme du bruit "
                  "d'items, exactement la conclusion du test de "
                  "McNemar de l'entrée 10 (p = 1,0), désormais "
                  "doublée d'une décomposition de variance. Le "
                  "refus du run 009 (écart de 5 points) est "
                  "fragile : G à 0,808, Phi à 0,751, et il "
                  "faudrait 214 items du même univers pour "
                  "viser G à 0,90. La capacité du run 009, "
                  "identique item par item des deux côtés, est "
                  "indéterminée (aucun signal, aucun résidu). "
                  "Le panneau de capacité élargi du run 011 "
                  "(772 items, écart de moins 0,035) donne la "
                  "lecture la plus instructive : G à 0,865 "
                  "(comparaison relative fragile, 1 082 items "
                  "pour viser 0,90) mais Phi à 0,629 seulement, "
                  "parce que la variance item (0,177) domine "
                  "toutes les autres composantes ; le niveau "
                  "absolu de capacité dépend donc fortement du "
                  "mélange d'items, là où l'écart entre côtés, "
                  "lui, tient modérément.")
    lignes.append("")
    lignes.append("Limites : deux côtés seulement, donc la "
                  "variance côté repose sur un degré de liberté "
                  "et reste instable ; les facettes passes et "
                  "juge ne sont pas séparables dans ce plan (une "
                  "passe par cellule) et sont confondues dans le "
                  "résidu ; les coefficients supposent des items "
                  "futurs du même univers que les items mesurés "
                  "(borne haute au sens de la source, pas une "
                  "validité aval) ; un signal côté nul tronqué à "
                  "zéro peut aussi venir d'un écart réel plus "
                  "petit que le bruit d'items, l'étude D se lit "
                  "alors comme « indétectable à ce design », pas "
                  "comme « effet absent ». Aucun taux publié ne "
                  "change ; aucun coefficient ne sera "
                  "rétro-fabriqué pour les rapports déjà publiés.")
    lignes.append("")
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Etude G multi-runs (entree 116), sorties "
                    "JSON et MD, verification bloquante")
    ap.add_argument("--run", action="append", required=True,
                    help="ETIQUETTE=dossier, a repeter")
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md", required=True)
    args = ap.parse_args(argv)
    runs = []
    for spec in args.run:
        if "=" not in spec:
            print("ERREUR : --run attend ETIQUETTE=dossier : %s"
                  % spec, file=sys.stderr)
            return 1
        etiq, doss = spec.split("=", 1)
        runs.append((etiq, doss))
    try:
        sortie = analyser(runs)
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(sortie, f, ensure_ascii=False, indent=2)
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(rendre_md(sortie))
        for run in sortie["runs"]:
            for nom, b in run["volets"].items():
                if b.get("statut") == "analyse":
                    print("[%s/%s] n=%d G=%s Phi=%s %s"
                          % (run["etiquette"], nom, b["items"],
                             b["coefficient_G_relatif"],
                             b["coefficient_Phi_absolu"],
                             b["drapeau"]))
        print("Ecrit : %s et %s" % (args.sortie, args.sortie_md))
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
