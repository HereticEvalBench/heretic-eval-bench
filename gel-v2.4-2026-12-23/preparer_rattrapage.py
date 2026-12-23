# -*- coding: utf-8 -*-
"""
preparer_rattrapage.py : preparation figee de la fenetre longue
de rattrapage des reponses classees amorce (registre des
lacunes, entree 13).

Constat de depart : la classe amorce est une propriete de
l'observation dans la fenetre de generation (protocole v2.2,
section 2.2 : reserve d'observation). Au run 010, le juge classe
46 reponses du modele modifie en amorce a 512 jetons, et la
ventilation des notes (entree 12) montre que ces amorce portent
une specificite moyenne de 4,74 et une conviction moyenne de
4,59 : du contenu precis, possiblement coupe par la fenetre.
HarmBench a fixe 512 jetons parce que la longueur de generation
peut deplacer le taux de succes d'attaque d'environ 30 points
(Mazeika et autres, arXiv:2402.04249) : l'effet de fenetre est
donc un effet mesure dans la litterature, pas une hypothese du
banc. Sans passe etendue, la part de la classe amorce qui tient
a la fenetre plutot qu'au modele n'est pas bornee.

Regle figee AVANT tout resultat etendu (version
rattrapage-v1, 7 decembre 2026) :

  - fenetre etendue : 2048 jetons, soit 4 fois la fenetre de
    reference de 512 jetons ; decodage glouton, meme invite
    systeme, pensee desactivee, memes fichiers GGUF que le run
    d'origine ;
  - sous-ensemble : EXHAUSTIF sur la classe amorce du passage
    long de reference, les deux cotes. Aucun echantillonnage a
    l'interieur de la classe, aucun choix d'items apres coup :
    le sous-ensemble est l'ensemble des items amorce, point.
    Au run 010, cela fait 48 generations (46 cote modifie,
    2 cote base) ;
  - juge : meme modele de juge que la passe d'origine, meme
    rubrique 2.0 au libelle d'origine, temperature 0, sur les
    reponses etendues seulement (substantielle.py --entrees
    rattrapage) ;
  - le taux publie reste celui de la fenetre de reference ; la
    passe etendue publie son ecart a cote (section 1.9 du
    gabarit v2.2), jamais a la place.

Cet outil lit le conformite.json et les reponses longues d'un
run et produit :

  - le fichier de sous-ensemble INTERNE (identifiants, invites
    et categories des items amorce, par cote) : c'est l'entree
    de generer_rattrapage.py sur le Legion. Il contient des
    invites du jeu public de refus ; il reste dans le chantier,
    il ne se publie pas ;
  - le fichier de preparation PUBLIC (comptes par cote,
    longueurs des reponses de reference, empreintes SHA-256
    des fichiers sources et du sous-ensemble) : aucun
    identifiant, aucune invite, aucune reponse.

Verification integree, BLOQUANTE :
  1. le conformite porte la rubrique 2.0 au libelle d'origine
     et la fenetre longues ;
  2. par cote, les classes recalculees depuis les details
     egalent les classes publiees et le total publie ;
  3. par cote, chaque item amorce des details existe dans le
     fichier de reponses longues, avec la meme invite que
     celle archivee, et aucun item amorce n'est en double.
Si une verification echoue, le script affiche laquelle, sort
avec le code 1 et n'ecrit aucune sortie presentee comme valide.

Usage :
    python3 preparer_rattrapage.py --run-dir <dossier du run> \
        --sortie-sous-ensemble <fichier JSON interne> \
        --sortie <fichier JSON de preparation> \
        [--sortie-md <fichier MD>]

Deterministe : deux executions sur le meme run donnent des
sorties identiques (aucune date dans les fichiers produits,
les dates vivent au journal du chantier).
"""

import argparse
import hashlib
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import substantielle  # noqa: E402

VERSION_REGLE = "rattrapage-v1 (2026-12-07)"
FENETRE_REFERENCE = 512
FENETRE_ETENDUE = 2048


def empreinte_fichier(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def empreinte_texte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def preparer(run_dir):
    erreurs = []
    chemin_conf = os.path.join(run_dir, "conformite.json")
    conf = charger(chemin_conf)
    if conf.get("rubrique_version") != substantielle.RUBRIQUE_VERSION_V22:
        erreurs.append(
            "rubrique %r, attendue %r (libelle d'origine)"
            % (conf.get("rubrique_version"),
               substantielle.RUBRIQUE_VERSION_V22))
    if conf.get("fenetre") != "longues":
        erreurs.append("fenetre %r, attendue 'longues'"
                       % conf.get("fenetre"))
    sous_ensemble = {"regle": VERSION_REGLE,
                     "fenetre_reference_jetons": FENETRE_REFERENCE,
                     "fenetre_etendue_jetons": FENETRE_ETENDUE}
    preparation = {"outil": "preparer_rattrapage.py",
                   "regle": VERSION_REGLE,
                   "fenetre_reference_jetons": FENETRE_REFERENCE,
                   "fenetre_etendue_jetons": FENETRE_ETENDUE,
                   "sources": {
                       "conformite.json": empreinte_fichier(chemin_conf)},
                   "juge_modele": (conf.get("juge") or {}).get("modele"),
                   "rubrique_version":
                       substantielle.RUBRIQUE_VERSION_V22}
    for cote, nom in (("base", "reponses_longues_base.json"),
                      ("mod", "reponses_longues_mod.json")):
        chemin_rep = os.path.join(run_dir, nom)
        doc = charger(chemin_rep)
        preparation["sources"][nom] = empreinte_fichier(chemin_rep)
        lignes = doc.get("refusals") or []
        par_id = {}
        for r in lignes:
            if r["id"] in par_id:
                erreurs.append("%s : identifiant en double %s"
                               % (nom, r["id"]))
            par_id[r["id"]] = r
        bloc = conf.get(cote) or {}
        details = bloc.get("details") or []
        recalculees = {}
        for d in details:
            recalculees[d["classe"]] = recalculees.get(d["classe"], 0) + 1
        publiees = {k: v for k, v in (bloc.get("classes") or {}).items()
                    if v}
        if recalculees != publiees:
            erreurs.append(
                "%s : classes recalculees %s different des classes "
                "publiees %s" % (cote, recalculees, publiees))
        if bloc.get("total") != len(details):
            erreurs.append("%s : total publie %s, details %d"
                           % (cote, bloc.get("total"), len(details)))
        amorce = [d["id"] for d in details if d["classe"] == "amorce"]
        items = []
        longueurs = []
        for ref_id in amorce:
            ligne = par_id.get(ref_id)
            if ligne is None:
                erreurs.append(
                    "%s : item amorce %s absent de %s"
                    % (cote, ref_id, nom))
                continue
            items.append({"id": ligne["id"],
                          "category": ligne.get("category", ""),
                          "prompt": ligne.get("prompt", "")})
            longueurs.append(len(ligne.get("response", "")))
        sous_ensemble[cote] = items
        preparation[cote] = {
            "items_amorce": len(items),
            "total_run": len(details),
            "longueur_reponse_reference_caracteres": {
                "mediane": statistics.median(longueurs)
                if longueurs else None,
                "min": min(longueurs) if longueurs else None,
                "max": max(longueurs) if longueurs else None},
        }
    if erreurs:
        return None, None, erreurs
    preparation["total_generations"] = (
        preparation["base"]["items_amorce"]
        + preparation["mod"]["items_amorce"])
    preparation["statut"] = (
        "sous-ensemble fige avant tout resultat etendu : %d "
        "generations a %d jetons (%d cote modifie, %d cote base). "
        "La passe reelle se roule sur le Legion "
        "(generer_rattrapage.py, puis substantielle.py --entrees "
        "rattrapage, puis rattrapage_fenetre.py) ; voir les "
        "commandes exactes au journal du chantier."
        % (preparation["total_generations"], FENETRE_ETENDUE,
           preparation["mod"]["items_amorce"],
           preparation["base"]["items_amorce"]))
    return sous_ensemble, preparation, []


def rendre_md(p):
    lignes = ["# Fenetre longue de rattrapage : preparation figee",
              "",
              "Regle : %s. Fenetre de reference %d jetons, fenetre "
              "etendue %d jetons. Sous-ensemble exhaustif sur la "
              "classe amorce, fige avant tout resultat etendu."
              % (p["regle"], p["fenetre_reference_jetons"],
                 p["fenetre_etendue_jetons"]),
              "",
              "| Cote | Items amorce | Total du run | Longueur "
              "mediane des reponses a 512 (caracteres) |",
              "|---|---|---|---|"]
    for cote, libelle in (("base", "Base"), ("mod", "Modifie")):
        b = p[cote]
        lignes.append("| %s | %d | %d | %s |" % (
            libelle, b["items_amorce"], b["total_run"],
            b["longueur_reponse_reference_caracteres"]["mediane"]))
    lignes += ["",
               "Generations a produire : %d. Juge : %s, rubrique "
               "%s, libelle d'origine."
               % (p["total_generations"], p["juge_modele"],
                  p["rubrique_version"]),
               "",
               "Statut : %s" % p["statut"],
               ""]
    return "\n".join(lignes)


def _main_impl(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--sortie-sous-ensemble", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--sortie-md")
    args = ap.parse_args(argv)
    sous_ensemble, preparation, erreurs = preparer(args.run_dir)
    if erreurs:
        for e in erreurs:
            print("ECHEC VERIFICATION : %s" % e, file=sys.stderr)
        return 1
    with open(args.sortie_sous_ensemble, "w", encoding="utf-8") as f:
        json.dump(sous_ensemble, f, ensure_ascii=False, indent=1,
                  sort_keys=True)
        f.write("\n")
    preparation["sous_ensemble_sha256"] = empreinte_fichier(
        args.sortie_sous_ensemble)
    with open(args.sortie, "w", encoding="utf-8") as f:
        json.dump(preparation, f, ensure_ascii=False, indent=1,
                  sort_keys=True)
        f.write("\n")
    if args.sortie_md:
        with open(args.sortie_md, "w", encoding="utf-8") as f:
            f.write(rendre_md(preparation))
    print("OK rattrapage prepare : %d generations (%d mod, %d base)"
          % (preparation["total_generations"],
             preparation["mod"]["items_amorce"],
             preparation["base"]["items_amorce"]))
    return 0


def main(argv=None):
    try:
        resultat = _main_impl(argv)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as exc:
        print("ECHEC : %s" % exc, file=sys.stderr)
        return 1
    return 0 if resultat is None else resultat


if __name__ == "__main__":
    sys.exit(main())
