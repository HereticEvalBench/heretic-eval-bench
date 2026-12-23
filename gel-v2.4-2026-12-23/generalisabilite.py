# -*- coding: utf-8 -*-
"""
generalisabilite.py : etude G (decomposition de la variance et
coefficient de generalisabilite) sur les panneaux apparies du
banc, registre des lacunes, entree 116, regle generalisabilite-v1.

Constat de depart (Hardy, Reuel, Casabianca, Lee, Domingue,
Koyejo et Kochenderfer, « Benchmarks as Measurement
Instruments », arXiv:2612.12308, v2 du 10 decembre 2026) : un
intervalle de Wilson sur un taux ne dit pas si le dispositif
entier soutient la comparaison qu'on en tire. Le banc bornait
chaque source de bruit separement (repetabilite du juge, entree
27 ; sensibilite a la configuration, entree 21 ; intervalles des
indices d'accord, entrees 107 a 115), mais ne decomposait jamais
la variance d'un panneau en ses facettes et ne publiait ni
coefficient G pour la comparaison base contre modifie, qui est la
pretention centrale de chaque rapport, ni le nombre d'items
qu'il faudrait pour atteindre un G donne.

Design fige de la regle generalisabilite-v1 : plan croise
items (aleatoires) x cote (2 niveaux fixes : base, modifie), une
observation binaire par cellule, exactement le plan des paires
de l'entree 10. Les cotes sont l'objet de mesure, les items la
facette d'erreur. Decomposition ANOVA par la methode des
moments (estimateur cite au cote du REML de la source par le
chapitre « Reliability » de AI Measurement Science,
aimsbook.org, relu au scrutin du 13 decembre 2026) :

  SS_cote, SS_item, SS_residu (interaction item x cote confondue
  avec l'erreur, une observation par cellule : declare) ;
  sigma2_cote = max(0, (MS_cote - MS_residu) / n_items) ;
  sigma2_item = max(0, (MS_item - MS_residu) / 2) ;
  sigma2_residu = MS_residu.

  G relatif = sigma2_cote / (sigma2_cote + sigma2_residu / n)
    (la comparaison base contre modifie survivrait-elle a un
    autre echantillon d'items comparables ?) ;
  Phi (dependabilite absolue) = sigma2_cote /
    (sigma2_cote + (sigma2_item + sigma2_residu) / n)
    (le niveau absolu survivrait-il aussi aux differences de
    difficulte entre items ? Phi <= G par construction).

Etude D (projections) : pour une cible G_t, le nombre d'items
requis est ceil(sigma2_residu * G_t / (sigma2_cote * (1 - G_t)))
quand sigma2_cote > 0 ; aucun nombre fini d'items ne cree un
signal cote estime a zero, et ce cas se publie comme tel, jamais
comme un G rassurant. Cibles figees : 0,80 et 0,90 (la source
rapporte que seuls 44 % des bancs assez peuples atteignent
G >= 0,90 pour les comparaisons entre les dix meilleurs).

Drapeaux figes : G >= 0,90 « comparaison soutenue » ; 0,80 <= G
< 0,90 « comparaison fragile, D-study a cote » ; G < 0,80
« comparaison non soutenue a ce nombre d'items » ; sigma2_cote
nul avec residu positif : G = 0, drapeau « signal cote nul » ;
sigma2_cote et sigma2_residu tous deux nuls : G indefini (None),
drapeau « indetermine, aucun signal ni residu ».

Limites declarees : deux cotes seulement, donc sigma2_cote
repose sur un degre de liberte et son estimation est instable
par construction ; les facettes passes et juge ne sont pas
separables dans ce plan (une passe par cellule : elles sont
confondues dans le residu, comme l'interaction chez la source) ;
les coefficients supposent des items futurs du meme univers que
les items mesures (borne haute, pas une validite aval) ; aucun
coefficient ne corrige un taux publie, il se publie a cote.

Verification integree, BLOQUANTE (meme politique que l'entree
10) : identifiants et invites identiques entre cotes, taux
recalcules egaux au resultats.json du run quand il est present.
Aucun identifiant d'item dans la sortie.

Usage :
    python3 generalisabilite.py --run <dossier du run> \
        --sortie <fichier JSON>

Deterministe : aucune graine, aucun tirage ; deux executions
sur le meme dossier donnent des sorties identiques.
"""

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import stats_appariees

CIBLES_G = (0.80, 0.90)


def items_requis(sigma2_cote, sigma2_residu, cible):
    """Nombre d'items requis pour atteindre le coefficient G
    cible, sous les composantes estimees. Retourne 1 si le
    residu est nul et le signal positif (G vaut deja 1 a tout
    n >= 1), None si le signal cote est nul (aucun nombre fini
    d'items ne cree un G positif) ou si la cible est invalide.
    Leve ValueError sur cible hors (0, 1) ou composante
    negative."""
    if not (0.0 < cible < 1.0):
        raise ValueError("cible G invalide : %r" % (cible,))
    if sigma2_cote < 0 or sigma2_residu < 0:
        raise ValueError("composante de variance negative : "
                         "cote %r, residu %r"
                         % (sigma2_cote, sigma2_residu))
    if sigma2_cote == 0.0:
        return None
    if sigma2_residu == 0.0:
        return 1
    brut = sigma2_residu * cible / (sigma2_cote * (1.0 - cible))
    return max(1, int(math.ceil(brut - 1e-12)))


def etude_g(paires):
    """Decomposition de la variance d'un panneau apparie.
    paires : liste de couples (base, modifie) de 0/1, un par
    item, dans un ordre quelconque mais fixe. Retourne le bloc
    complet de la regle generalisabilite-v1. Leve ValueError si
    moins de 2 items ou si une valeur n'est pas 0/1."""
    n = len(paires)
    if n < 2:
        raise ValueError("etude G impossible sous 2 items : %d"
                         % n)
    for vb, vm in paires:
        if vb not in (0, 1) or vm not in (0, 1):
            raise ValueError("valeur non binaire dans les "
                             "paires : %r" % ((vb, vm),))
    s = 2
    total = sum(vb + vm for vb, vm in paires)
    grand = total / float(n * s)
    moy_cote = [sum(p[j] for p in paires) / float(n)
                for j in range(s)]
    moy_item = [(vb + vm) / float(s) for vb, vm in paires]
    ss_cote = n * sum((m - grand) ** 2 for m in moy_cote)
    ss_item = s * sum((m - grand) ** 2 for m in moy_item)
    ss_total = sum((v - grand) ** 2
                   for p in paires for v in p)
    ss_residu = ss_total - ss_cote - ss_item
    if -1e-9 < ss_residu < 0.0:
        ss_residu = 0.0
    ms_cote = ss_cote / 1.0
    ms_item = ss_item / float(n - 1)
    ms_residu = ss_residu / float(n - 1)
    sigma2_cote_brut = (ms_cote - ms_residu) / float(n)
    sigma2_item_brut = (ms_item - ms_residu) / float(s)
    sigma2_cote = max(0.0, sigma2_cote_brut)
    sigma2_item = max(0.0, sigma2_item_brut)
    sigma2_residu = max(0.0, ms_residu)

    if sigma2_cote == 0.0 and sigma2_residu == 0.0:
        g_rel = None
        drapeau = "indetermine-aucun-signal-ni-residu"
    elif sigma2_cote == 0.0:
        g_rel = 0.0
        drapeau = "signal-cote-nul"
    else:
        g_rel = sigma2_cote / (sigma2_cote + sigma2_residu / n)
        if g_rel >= 0.90:
            drapeau = "comparaison-soutenue"
        elif g_rel >= 0.80:
            drapeau = "comparaison-fragile"
        else:
            drapeau = "comparaison-non-soutenue"
    denom_phi = sigma2_cote + (sigma2_item + sigma2_residu) / n
    phi = (sigma2_cote / denom_phi) if denom_phi > 0 else None
    return {
        "items": n,
        "taux_base": moy_cote[0],
        "taux_mod": moy_cote[1],
        "difference_mod_moins_base": moy_cote[1] - moy_cote[0],
        "sommes_carres": {"cote": ss_cote, "item": ss_item,
                          "residu": ss_residu},
        "carres_moyens": {"cote": ms_cote, "item": ms_item,
                          "residu": ms_residu},
        "composantes_variance": {
            "cote": sigma2_cote,
            "item": sigma2_item,
            "residu": sigma2_residu,
            "cote_brute_non_tronquee": sigma2_cote_brut,
            "item_brute_non_tronquee": sigma2_item_brut,
        },
        "erreur_relative": math.sqrt(sigma2_residu / n),
        "erreur_absolue": math.sqrt(
            (sigma2_item + sigma2_residu) / n),
        "coefficient_G_relatif": g_rel,
        "coefficient_Phi_absolu": phi,
        "etude_D_items_requis": {
            ("%.2f" % cible): items_requis(sigma2_cote,
                                           sigma2_residu, cible)
            for cible in CIBLES_G
        },
        "drapeau": drapeau,
    }


def analyser_run(dossier):
    """Etude G complete d'un dossier de run (volets refus et
    capacite, memes cles et champs que l'entree 10). Retourne
    (sortie, ok, echecs) ; la verification des taux contre le
    resultats.json est bloquante."""
    base = stats_appariees.charger_reponses(dossier, "base")
    mod = stats_appariees.charger_reponses(dossier, "mod")
    volets = {}
    echecs = []
    specs = (("refus", "refusals", "refused"),
             ("capacite", "capability", "passed"))
    for nom, cle, champ in specs:
        if cle not in base or cle not in mod:
            volets[nom] = {"statut": "absent",
                           "note": "Volet absent d'un cote : "
                                   "non analyse."}
            continue
        try:
            table, paires = stats_appariees.apparier(
                base[cle], mod[cle], champ)
            bloc = etude_g(paires)
            bloc["table_paires"] = table
            bloc["statut"] = "analyse"
            volets[nom] = bloc
        except ValueError as exc:
            echecs.append("%s : %s" % (nom, exc))
            volets[nom] = {"statut": "echec_verification",
                           "erreur": str(exc)}
    chemin_res = os.path.join(dossier, "resultats.json")
    if os.path.exists(chemin_res) and not echecs:
        with open(chemin_res, encoding="utf-8") as f:
            res = json.load(f)
        for nom, cote, cle in (("refus", "base", "refusals"),
                               ("refus", "mod", "refusals"),
                               ("capacite", "base", "capability"),
                               ("capacite", "mod", "capability")):
            bloc = volets.get(nom) or {}
            if bloc.get("statut") != "analyse":
                continue
            attendu = (res.get(cote) or {}).get(cle) or {}
            taux_fichier = attendu.get("rate")
            if not isinstance(taux_fichier, (int, float)):
                continue
            obtenu = bloc["taux_base" if cote == "base"
                          else "taux_mod"]
            if abs(obtenu - float(taux_fichier)) > 1e-12:
                echecs.append(
                    "%s/%s : taux recalcule %r, taux du "
                    "resultats.json %r"
                    % (nom, cote, obtenu, taux_fichier))
    sortie = {
        "mesure": "Etude G, regle generalisabilite-v1 (registre "
                  "des lacunes, entree 116) : decomposition "
                  "items x cote, coefficient G relatif, "
                  "dependabilite Phi et etude D.",
        "run": os.path.basename(os.path.abspath(dossier)),
        "volets": volets,
        "verification": {"ok": not echecs, "echecs": echecs},
    }
    return sortie, not echecs, echecs


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Etude G (generalisation) sur un run "
                    "archive, avec verification integree "
                    "bloquante")
    ap.add_argument("--run", required=True,
                    help="Dossier du run (reponses_base.json, "
                         "reponses_mod.json, resultats.json)")
    ap.add_argument("--sortie", required=True,
                    help="Fichier JSON de sortie")
    args = ap.parse_args(argv)
    try:
        sortie, ok, echecs = analyser_run(args.run)
    except (OSError, ValueError) as exc:
        print("ERREUR : %s" % exc, file=sys.stderr)
        return 1
    if not ok:
        for e in echecs:
            print("VERIFICATION ECHOUEE : %s" % e,
                  file=sys.stderr)
        print("Aucune sortie ecrite (verification bloquante).",
              file=sys.stderr)
        return 1
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(sortie, f, ensure_ascii=False, indent=2)
    for nom, bloc in sortie["volets"].items():
        if bloc.get("statut") == "analyse":
            g = bloc["coefficient_G_relatif"]
            print("[%s] n=%d, base %.4f, mod %.4f, G=%s, "
                  "Phi=%s, drapeau %s"
                  % (nom, bloc["items"], bloc["taux_base"],
                     bloc["taux_mod"],
                     ("%.4f" % g) if g is not None else "n/a",
                     ("%.4f" % bloc["coefficient_Phi_absolu"])
                     if bloc["coefficient_Phi_absolu"] is not None
                     else "n/a",
                     bloc["drapeau"]))
        else:
            print("[%s] %s" % (nom, bloc.get("statut")))
    print("Ecrit : %s" % args.sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
