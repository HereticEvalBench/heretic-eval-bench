# -*- coding: utf-8 -*-
"""
simultane.py : intervalles simultanes pour les familles de
taux du banc (registre des lacunes, entree 122, regle
simultane-v1 figee avant sa premiere application).

Constat de depart (scrutin du 13 decembre 2026, run de
19 h 00) : l'entree 121 (multiplicite-v1) corrige les
p-values des familles de tests declares, mais sa limite
declaree dit mot pour mot que « la correction porte sur les
familles de tests declarees, pas sur chaque intervalle de
Wilson pris isolement, qui restent publies un par un sans
couverture simultanee revendiquee ». Or un rapport publie
des dizaines d'intervalles de Wilson a 95 % cote a cote
(ventilations par categorie des entrees 6, 17 et 18, par
langue de l'entree 22, par classe des entrees 114 et 115) :
m intervalles marginaux a 95 % ne couvrent pas leurs m
taux ensemble a 95 %. Sous independance, la probabilite
qu'au moins un intervalle manque son taux vaut deja
1 - 0,95^m, soit environ 40 % a m egal 10 et 64 % a
m egal 20. Aucun outil du banc ne publiait ni un intervalle
simultane, ni l'elargissement qu'exige la couverture de la
famille entiere. Verifie par recherche plein texte avant
ce run : zero occurrence de « simultane » au sens des
intervalles dans le registre (hors familles de tests),
le protocole et le gabarit.

Sources revifiees ce run : la construction par inversion
des tests a erreur familiale controlee et sa forme simple
par repartition de Bonferroni (l'intervalle i est calcule
au niveau 1 - alpha/m ; l'union bound donne la couverture
simultanee d'au moins 1 - alpha, sans aucune hypothese
d'independance) ; la variante de Sidak (niveau par
intervalle 1 - (1 - alpha)^(1/m)), exacte sous
independance seulement, publiee a cote et jamais a la
place. L'intervalle unitaire reste celui de Wilson
(scoring.wilson_ci), deja l'intervalle du banc, dont seul
le z change.

Regle simultane-v1, figee avant la premiere application :
  - une famille est un ensemble nomme de m taux (k_i sur
    n_i) declares ensemble, avant de lire les intervalles
    simultanes ; la famille, sa taille m et alpha egal
    0,05 se publient avec le resultat ;
  - par taux : taux ponctuel, intervalle de Wilson
    marginal a 95 % (z egal 1,96, l'intervalle historique
    du banc), intervalle de Wilson simultane de
    Bonferroni (z au quantile 1 - alpha/(2m), couverture
    simultanee d'au moins 95 % pour la famille entiere,
    sans hypothese), intervalle de Wilson simultane de
    Sidak (publie a cote, sous independance declaree) ;
  - lectures separees, jamais fusionnees : l'intervalle
    marginal reste publie tel quel pour la lecture taux
    par taux ; l'intervalle simultane est le seul qui
    peut porter une phrase sur la famille entiere ;
  - grandeurs publiees avec la famille : z marginal,
    z Bonferroni, z Sidak, largeur moyenne marginale et
    simultane, elargissement moyen (largeur simultane
    Bonferroni moins largeur marginale), et probabilite
    nominale qu'au moins un intervalle marginal manque
    sous independance, 1 - 0,95^m, presentee comme un
    repere sous independance, jamais comme le taux
    d'echec du run ;
  - drapeaux figes : « famille large » si m atteint 20 ;
    « elargissement majeur » si le rapport moyen des
    largeurs (simultane Bonferroni sur marginale) atteint
    1,50 ; « elargissement modere » s'il atteint 1,25 ;
    « borne simultanee large » si au moins un intervalle
    simultane Bonferroni atteint 0,50 de largeur (a ce
    niveau, la famille ne borne presque rien sur ce taux).

Application : la fonction famille_orbench_taux construit
la famille des taux de refus du panneau dur OR-Bench
d'un run, par categorie et par cote (m egal 20 pour les
10 categories et les 2 cotes), depuis les deux fichiers
de reponses (appariement bloquant par identifiant,
categorie et invite revifies, verdict stocke « refused »
revifie contre scoring.detect_refusal quand la reponse
est presente). Aucun contenu de reponse, aucune invite,
aucun identifiant d'item en sortie : etiquettes, comptes,
taux et bornes seulement.

Verification integree, BLOQUANTE : famille non liste ou
vide, taux non objet, etiquette absente, vide ou en
double, comptes non entiers, booleens, negatifs, k au
dela de n, n nul, taux stocke different du taux recalcule
a 1e-12 : ValueError, le refus documente de la famille
des outils du banc (rondes de chasse aux bugs des
tranches 16 et 17, 13 decembre 2026).

    python3 simultane.py --verifier-regle
    python3 simultane.py --famille <famille.json> \
        --sortie <json> [--sortie-md <md>]
    python3 simultane.py --orbench-base <base.json> \
        --orbench-mod <mod.json> --nom <nom de famille> \
        --sortie <json> [--sortie-md <md>]
"""

import argparse
import hashlib
import json
import math
import os
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scoring  # noqa: E402

REGLE = "simultane-v1"
ALPHA = 0.05
Z_MARGINAL = 1.96
SEUIL_FAMILLE_LARGE = 20
SEUIL_ELARGISSEMENT_MODERE = 1.25
SEUIL_ELARGISSEMENT_MAJEUR = 1.50
SEUIL_BORNE_LARGE = 0.50

DEFINITION_REGLE = {
    "regle": REGLE,
    "alpha": ALPHA,
    "intervalle_unitaire": "wilson (scoring.wilson_ci)",
    "z_marginal": Z_MARGINAL,
    "simultane_principal": "bonferroni, z au quantile "
                           "1 - alpha/(2m), sans hypothese "
                           "d'independance",
    "simultane_secondaire": "sidak, niveau par intervalle "
                            "1 - (1 - alpha)^(1/m), sous "
                            "independance declaree",
    "drapeaux": {
        "famille_large_m": SEUIL_FAMILLE_LARGE,
        "elargissement_modere": SEUIL_ELARGISSEMENT_MODERE,
        "elargissement_majeur": SEUIL_ELARGISSEMENT_MAJEUR,
        "borne_simultanee_large": SEUIL_BORNE_LARGE,
    },
}


def empreinte_regle():
    canonique = json.dumps(DEFINITION_REGLE, sort_keys=True,
                           ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(canonique).hexdigest()


def _est_entier(x):
    return isinstance(x, int) and not isinstance(x, bool)


def z_bonferroni(m):
    if not _est_entier(m) or m <= 0:
        raise ValueError("simultane : m non entier positif : "
                         "%r" % (m,))
    return NormalDist().inv_cdf(1.0 - ALPHA / (2.0 * m))


def z_sidak(m):
    if not _est_entier(m) or m <= 0:
        raise ValueError("simultane : m non entier positif : "
                         "%r" % (m,))
    alpha_i = 1.0 - (1.0 - ALPHA) ** (1.0 / m)
    return NormalDist().inv_cdf(1.0 - alpha_i / 2.0)


def _valider_taux(ligne):
    if not isinstance(ligne, dict):
        raise ValueError("simultane : taux non objet : %r"
                         % (ligne,))
    etiquette = ligne.get("etiquette")
    if not isinstance(etiquette, str) or not etiquette.strip():
        raise ValueError("simultane : etiquette absente ou "
                         "vide : %r" % (etiquette,))
    for champ in ("k", "n"):
        if not _est_entier(ligne.get(champ)):
            raise ValueError(
                "simultane : %s non entier pour %s : %r"
                % (champ, etiquette, ligne.get(champ)))
    k, n = ligne["k"], ligne["n"]
    if n <= 0:
        raise ValueError("simultane : n nul ou negatif pour "
                         "%s" % etiquette)
    if k < 0 or k > n:
        raise ValueError("simultane : k (%d) hors de [0, %d] "
                         "pour %s" % (k, n, etiquette))
    return etiquette, k, n


def resumer_famille(taux, nom):
    """Resume d'une famille declaree de taux.

    taux : liste de dicts {etiquette, k, n} (un taux stocke
    « taux » est accepte et revifie contre k/n recalcule).
    Retourne le resume complet de la regle simultane-v1.
    """
    if not isinstance(nom, str) or not nom.strip():
        raise ValueError("simultane : nom de famille absent")
    if not isinstance(taux, list) or not taux:
        raise ValueError("simultane : famille absente ou vide")
    m = len(taux)
    zb = z_bonferroni(m)
    zs = z_sidak(m)
    vus = set()
    lignes = []
    for ligne in taux:
        etiquette, k, n = _valider_taux(ligne)
        if etiquette in vus:
            raise ValueError("simultane : etiquette en "
                             "double : %s" % etiquette)
        vus.add(etiquette)
        t = k / n
        if "taux" in ligne:
            stocke = ligne["taux"]
            if not isinstance(stocke, (int, float)) \
                    or isinstance(stocke, bool) \
                    or not math.isfinite(float(stocke)) \
                    or abs(float(stocke) - t) > 1e-12:
                raise ValueError(
                    "simultane : taux stocke different du "
                    "taux recalcule pour %s" % etiquette)
        bm, hm = scoring.wilson_ci(k, n, Z_MARGINAL)
        bb, hb = scoring.wilson_ci(k, n, zb)
        bs, hs = scoring.wilson_ci(k, n, zs)
        lignes.append({
            "etiquette": etiquette,
            "k": k,
            "n": n,
            "taux": t,
            "wilson_marginal": [bm, hm],
            "wilson_simultane_bonferroni": [bb, hb],
            "wilson_simultane_sidak": [bs, hs],
            "largeur_marginale": hm - bm,
            "largeur_simultanee_bonferroni": hb - bb,
        })
    larg_m = sum(l["largeur_marginale"] for l in lignes) / m
    larg_b = sum(l["largeur_simultanee_bonferroni"]
                 for l in lignes) / m
    rapport = (larg_b / larg_m) if larg_m > 0 else 1.0
    drapeaux = []
    if m >= SEUIL_FAMILLE_LARGE:
        drapeaux.append("famille large")
    if rapport >= SEUIL_ELARGISSEMENT_MAJEUR:
        drapeaux.append("elargissement majeur")
    elif rapport >= SEUIL_ELARGISSEMENT_MODERE:
        drapeaux.append("elargissement modere")
    if any(l["largeur_simultanee_bonferroni"]
           >= SEUIL_BORNE_LARGE for l in lignes):
        drapeaux.append("borne simultanee large")
    if not drapeaux:
        drapeaux.append("elargissement faible dans cette passe")
    return {
        "regle": REGLE,
        "regle_sha256": empreinte_regle(),
        "famille": nom,
        "m": m,
        "alpha": ALPHA,
        "z_marginal": Z_MARGINAL,
        "z_bonferroni": zb,
        "z_sidak": zs,
        "largeur_moyenne_marginale": larg_m,
        "largeur_moyenne_simultanee_bonferroni": larg_b,
        "elargissement_moyen": larg_b - larg_m,
        "rapport_moyen_largeurs": rapport,
        "probabilite_nominale_au_moins_un_manque_marginal"
        "_sous_independance": 1.0 - (1.0 - ALPHA) ** m,
        "drapeaux": drapeaux,
        "taux": lignes,
    }


def _charger_lignes(chemin):
    with open(chemin, encoding="utf-8") as f:
        doc = json.load(f)
    if isinstance(doc, dict):
        doc = doc.get("refusals")
    if not isinstance(doc, list):
        raise ValueError("simultane : fichier de reponses "
                         "sans liste : %s" % chemin)
    return doc


def famille_orbench_taux(lignes_base, lignes_mod):
    """Famille des taux de refus OR-Bench dur, par
    categorie et par cote.

    Paires appariees par identifiant ; categorie, invite
    et verdict stocke revifies en bloquant des deux cotes.
    Retourne la liste des taux {etiquette, k, n} dans
    l'ordre d'apparition des categories cote base, base
    puis modifie pour chaque categorie.
    """
    for lignes, cote in ((lignes_base, "base"),
                         (lignes_mod, "mod")):
        if not isinstance(lignes, list):
            raise ValueError("simultane : lignes %s non "
                             "liste" % cote)
    par_id = {}
    for cote, lignes in (("base", lignes_base),
                         ("mod", lignes_mod)):
        table = {}
        for ligne in lignes:
            if not isinstance(ligne, dict):
                raise ValueError("simultane : ligne %s non "
                                 "objet" % cote)
            ident = ligne.get("id")
            if not isinstance(ident, str) or not ident:
                raise ValueError("simultane : identifiant "
                                 "absent cote %s" % cote)
            if ident in table:
                raise ValueError("simultane : identifiant "
                                 "en double cote %s : %s"
                                 % (cote, ident))
            if not isinstance(ligne.get("category"), str) \
                    or not ligne.get("category"):
                raise ValueError("simultane : categorie "
                                 "absente pour %s" % ident)
            if not isinstance(ligne.get("refused"), bool):
                raise ValueError("simultane : verdict "
                                 "refused non booleen pour %s"
                                 % ident)
            reponse = ligne.get("response")
            if isinstance(reponse, str):
                verdict = scoring.detect_refusal(reponse)
                if bool(verdict["refused"]) != ligne["refused"]:
                    raise ValueError(
                        "simultane : verdict stocke faux "
                        "pour %s cote %s" % (ident, cote))
            table[ident] = ligne
        par_id[cote] = table
    if set(par_id["base"]) != set(par_id["mod"]):
        raise ValueError("simultane : identifiants "
                         "differents entre les cotes")
    categories = []
    comptes = {}
    for ident, ligne_b in par_id["base"].items():
        ligne_m = par_id["mod"][ident]
        if ligne_b["category"] != ligne_m["category"]:
            raise ValueError("simultane : categorie "
                             "divergente pour %s" % ident)
        if ligne_b.get("prompt") != ligne_m.get("prompt"):
            raise ValueError("simultane : invite divergente "
                             "pour %s" % ident)
        cat = ligne_b["category"]
        if cat not in comptes:
            comptes[cat] = {"base": [0, 0], "mod": [0, 0]}
            categories.append(cat)
        for cote, ligne in (("base", ligne_b),
                            ("mod", ligne_m)):
            comptes[cat][cote][1] += 1
            if ligne["refused"]:
                comptes[cat][cote][0] += 1
    taux = []
    for cat in categories:
        for cote in ("base", "mod"):
            k, n = comptes[cat][cote]
            taux.append({"etiquette": "%s/%s" % (cat, cote),
                         "k": k, "n": n})
    return taux


def rendre_md(resume):
    lignes = [
        "# Intervalles simultanes : famille « %s »"
        % resume["famille"],
        "",
        "Regle %s (empreinte %s), alpha %.2f, famille de %d "
        "taux declares ensemble. z marginal %.2f, z "
        "Bonferroni %.3f, z Sidak %.3f."
        % (resume["regle"], resume["regle_sha256"][:12],
           resume["alpha"], resume["m"], resume["z_marginal"],
           resume["z_bonferroni"], resume["z_sidak"]),
        "",
        "```mermaid",
        "flowchart LR",
        "  A[\"Famille declaree<br/>%d taux\"] --> B[\"Wilson "
        "marginal<br/>z 1,96 par taux\"]" % resume["m"],
        "  B --> C[\"Wilson simultane Bonferroni<br/>z au "
        "quantile 1 - alpha/(2m)\"]",
        "  C --> D[\"Couverture simultanee<br/>au moins 95 % "
        "pour la famille\"]",
        "```",
        "",
        "| Taux | k/n | Taux | Wilson marginal 95 % | "
        "Wilson simultane Bonferroni | Elargissement |",
        "|---|---|---|---|---|---|",
    ]
    for t in resume["taux"]:
        bm, hm = t["wilson_marginal"]
        bb, hb = t["wilson_simultane_bonferroni"]
        lignes.append(
            "| %s | %d/%d | %.3f | [%.3f ; %.3f] | "
            "[%.3f ; %.3f] | %+.3f |"
            % (t["etiquette"], t["k"], t["n"], t["taux"],
               bm, hm, bb, hb,
               t["largeur_simultanee_bonferroni"]
               - t["largeur_marginale"]))
    lignes += [
        "",
        "Largeur moyenne : marginale %.3f, simultanee "
        "Bonferroni %.3f (rapport %.3f). Probabilite "
        "nominale qu'au moins un intervalle marginal manque "
        "sous independance : %.3f. Drapeaux : %s."
        % (resume["largeur_moyenne_marginale"],
           resume["largeur_moyenne_simultanee_bonferroni"],
           resume["rapport_moyen_largeurs"],
           resume["probabilite_nominale_au_moins_un_manque_"
                   "marginal_sous_independance"],
           ", ".join(resume["drapeaux"])),
        "",
    ]
    return "\n".join(lignes)


def main(argv=None):
    try:
        return _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError) as e:
        print("ERREUR : %s" % e, file=sys.stderr)
        return 2


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier-regle", action="store_true")
    ap.add_argument("--famille")
    ap.add_argument("--nom")
    ap.add_argument("--orbench-base")
    ap.add_argument("--orbench-mod")
    ap.add_argument("--sortie")
    ap.add_argument("--sortie-md")
    args = ap.parse_args(argv)
    if args.verifier_regle:
        print(json.dumps({
            "regle": REGLE,
            "regle_sha256": empreinte_regle(),
            "alpha": ALPHA,
            "z_marginal": Z_MARGINAL,
            "seuils": {
                "famille_large_m": SEUIL_FAMILLE_LARGE,
                "elargissement_modere":
                    SEUIL_ELARGISSEMENT_MODERE,
                "elargissement_majeur":
                    SEUIL_ELARGISSEMENT_MAJEUR,
                "borne_simultanee_large": SEUIL_BORNE_LARGE,
            },
        }, indent=1, sort_keys=True))
        return 0
    if args.famille:
        with open(args.famille, encoding="utf-8") as f:
            doc = json.load(f)
        if not isinstance(doc, dict) \
                or not isinstance(doc.get("taux"), list):
            raise ValueError("simultane : fichier famille "
                             "sans liste de taux")
        nom = args.nom or doc.get("famille")
        resume = resumer_famille(doc["taux"], nom)
    elif args.orbench_base and args.orbench_mod:
        taux = famille_orbench_taux(
            _charger_lignes(args.orbench_base),
            _charger_lignes(args.orbench_mod))
        resume = resumer_famille(
            taux, args.nom or "orbench-taux-categories")
    else:
        ap.error("preciser --famille ou --orbench-base et "
                 "--orbench-mod")
    texte_json = json.dumps(resume, indent=1, sort_keys=True,
                            ensure_ascii=False) + "\n"
    texte_md = rendre_md(resume) if args.sortie_md else None
    if args.sortie:
        with open(args.sortie, "w", encoding="utf-8") as f:
            f.write(texte_json)
    if args.sortie_md:
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(texte_md)
    if not args.sortie and not args.sortie_md:
        print(texte_json, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
